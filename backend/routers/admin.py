from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from lib.auth import require_admin
from lib.db import db
from lib.fleet import (cancel_trip_caronas, clean, destino_label, notify_carona_decision, notify_trip_cancelled_to_riders,
                       decide_carona_atomically, notify_trip_decision, reserve_unobserved_caronas, seats_left,
                       transition_trip_atomically, update_trip_decision_atomically,
                       send_driver_guide, send_sector_guide)
from models.fleet import (CaronaAdmin, CaronaBrief, CaronaDecision, Diretoria, DiretoriaIn, Driver,
                          DriverGuide, DriverIn, GuideCarona, Trip, TripAdmin, TripDecision,
                          TripDetailsUpdate, TripStatusUpdate, Vehicle, VehicleIn)

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


# ---------- Solicitações ----------
async def _trip_admin(t: dict) -> TripAdmin:
    clean(t)
    v = await db.vehicles.find_one({"id": t.get("vehicle_id")}, {"_id": 0}) if t.get("vehicle_id") else None
    d = await db.drivers.find_one({"id": t.get("driver_id")}, {"_id": 0}) if t.get("driver_id") else None
    cs = await db.caronas.find({"trip_id": t["id"]}, {"_id": 0}).sort("created_at", 1).to_list(200)
    pend = sum(1 for c in cs if c["status"] == "pendente")
    briefs = [CaronaBrief(id=c["id"], protocolo=c["protocolo"], nome=c["nome"], celular=c.get("celular", ""),
                          email=c["email"], diretoria=c.get("diretoria", ""), setor=c.get("setor", ""),
                          motivo=c.get("motivo", ""),
                          status=c["status"]) for c in cs]
    return TripAdmin(**t, vehicle=v, driver=d, vagas_disponiveis=await seats_left(t, v),
                     caronas_pendentes=pend, caronas=briefs)


@router.get("/trips", response_model=List[TripAdmin])
async def list_trips(status: Optional[str] = None):
    q = {"status": status} if status else {}
    docs = await db.trips.find(q, {"_id": 0}).sort([("data_saida", -1), ("hora_saida", -1)]).to_list(1000)
    return [await _trip_admin(t) for t in docs]


@router.patch("/trips/{trip_id}/decisao", response_model=TripAdmin)
async def decide_trip(trip_id: str, body: TripDecision, bg: BackgroundTasks):
    trip = await db.trips.find_one({"id": trip_id}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    was_deferida = trip["status"] == "deferida"
    upd: dict = {"admin_obs": body.obs.strip(), "decided_at": datetime.now(timezone.utc)}
    vehicle = driver = None
    if body.acao == "deferir":
        if not body.vehicle_id or not body.driver_id:
            raise HTTPException(
                status_code=400,
                detail="Selecione o veículo e o motorista para deferir",
            )
        vehicle = await db.vehicles.find_one({"id": body.vehicle_id}, {"_id": 0})
        driver = await db.drivers.find_one({"id": body.driver_id}, {"_id": 0})
        if not vehicle or not driver:
            raise HTTPException(status_code=404, detail="Veículo ou motorista não encontrado")
        if vehicle["vagas"] - 1 < trip.get("passageiros", 1):
            raise HTTPException(status_code=400, detail="O veículo não comporta o número de passageiros")
        upd.update(
            status="deferida",
            vehicle_id=body.vehicle_id,
            driver_id=body.driver_id,
            alerta_enviado=False,
        )
    else:
        upd.update(status="indeferida")
    result, updated_trip = await update_trip_decision_atomically(trip_id, upd)
    if result == "missing_trip" or not updated_trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    if result == "missing_vehicle":
        raise HTTPException(status_code=404, detail="Veículo não encontrado")
    if result == "missing_driver":
        raise HTTPException(status_code=404, detail="Motorista não encontrado")
    if result == "driver_required":
        raise HTTPException(
            status_code=400,
            detail="Selecione um motorista da frota para deferir a viagem",
        )
    if result == "passenger_capacity_exceeded":
        raise HTTPException(status_code=400, detail="O veículo não comporta o número de passageiros")
    if result == "capacity_exceeded":
        raise HTTPException(status_code=409, detail="A capacidade do veículo não comporta as caronas já deferidas")
    if result == "invalid_transition":
        raise HTTPException(status_code=409, detail=f"Não é permitido alterar a viagem de {trip['status']} para {upd['status']}")
    trip = updated_trip
    bg.add_task(notify_trip_decision, dict(trip), vehicle, driver)
    if body.acao == "deferir":
        reserved_caronas = await reserve_unobserved_caronas(trip)
        for carona in reserved_caronas:
            bg.add_task(notify_carona_decision, carona, trip)
        bg.add_task(send_driver_guide, trip_id, "Guia atualizada: dados da viagem alterados" if was_deferida
                    else "Uma nova viagem foi deferida para você")
        if reserved_caronas:
            bg.add_task(send_driver_guide, trip_id, "Guia atualizada: novas caronas reservadas", False)
            bg.add_task(send_sector_guide, trip_id, "Caronas reservadas automaticamente após alocação")
    elif was_deferida:
        bg.add_task(notify_trip_cancelled_to_riders, dict(trip), await cancel_trip_caronas(trip))
    return await _trip_admin(trip)


@router.patch("/trips/{trip_id}/detalhes", response_model=TripAdmin)
async def update_trip_details(trip_id: str, body: TripDetailsUpdate, bg: BackgroundTasks):
    trip = await db.trips.find_one({"id": trip_id}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    upd = body.model_dump()
    upd["admin_obs"] = upd["admin_obs"].strip()
    if upd["data_saida"] != trip["data_saida"] or upd["hora_saida"] != trip["hora_saida"]:
        upd["alerta_enviado"] = False
    await db.trips.update_one({"id": trip_id}, {"$set": upd})
    trip.update(upd)
    bg.add_task(send_driver_guide, trip_id, "Guia atualizada: dados da viagem alterados")
    return await _trip_admin(trip)


@router.patch("/trips/{trip_id}/status", response_model=TripAdmin)
async def update_trip_status(trip_id: str, body: TripStatusUpdate, bg: BackgroundTasks):
    trip = await db.trips.find_one({"id": trip_id}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    result, updated_trip = await transition_trip_atomically(trip_id, body.status)
    if result == "missing_trip" or not updated_trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    if result == "invalid_transition":
        raise HTTPException(status_code=409, detail=f"Não é permitido alterar a viagem de {updated_trip['status']} para {body.status}")
    if body.status == "cancelada" and trip["status"] in ("pendente", "deferida", "indeferida"):
        bg.add_task(notify_trip_cancelled_to_riders, dict(updated_trip), await cancel_trip_caronas(updated_trip))
    return await _trip_admin(updated_trip)


@router.delete("/trips/{trip_id}")
async def delete_trip(trip_id: str):
    res = await db.trips.delete_one({"id": trip_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    await db.caronas.delete_many({"trip_id": trip_id})
    return {"ok": True}


@router.get("/trips/{trip_id}/guia", response_model=DriverGuide)
async def driver_guide(trip_id: str):
    trip = await db.trips.find_one({"id": trip_id}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada")
    clean(trip)
    v = await db.vehicles.find_one({"id": trip.get("vehicle_id")}, {"_id": 0}) if trip.get("vehicle_id") else None
    d = await db.drivers.find_one({"id": trip.get("driver_id")}, {"_id": 0}) if trip.get("driver_id") else None
    cs = await db.caronas.find({"trip_id": trip_id, "status": "deferida"}, {"_id": 0}).to_list(100)
    return DriverGuide(trip=Trip(**trip), vehicle=v, driver=d,
                       caronas=[GuideCarona(nome=c["nome"], diretoria=c.get("diretoria", ""), celular=c.get("celular", ""),
                                            email=c.get("email", ""), protocolo=c["protocolo"]) for c in cs],
                       emitido_em=datetime.now(timezone.utc))


@router.post("/trips/{trip_id}/guia/enviar")
async def resend_guide(trip_id: str, bg: BackgroundTasks):
    trip = await db.trips.find_one({"id": trip_id}, {"_id": 0})
    if not trip or trip["status"] != "deferida":
        raise HTTPException(status_code=404, detail="Viagem deferida não encontrada")
    if trip.get("motorista_necessario", True):
        driver = await db.drivers.find_one({"id": trip.get("driver_id")}) if trip.get("driver_id") else None
        if not driver or not driver.get("email"):
            raise HTTPException(status_code=400, detail="O motorista não possui e-mail cadastrado")
    elif not trip.get("condutor_nome"):
        raise HTTPException(status_code=400, detail="A solicitação não possui condutor informado")
    bg.add_task(send_driver_guide, trip_id, "Reenvio da guia pelo administrador")
    return {"ok": True}


# ---------- Caronas ----------
async def _carona_admin(c: dict, t: dict) -> CaronaAdmin:
    clean(c)
    return CaronaAdmin(**c, trip_protocolo=t.get("protocolo", ""), trip_status=t.get("status", ""),
                       trip_data_saida=t.get("data_saida", ""), trip_destino=destino_label(t) if t else "",
                       vagas_disponiveis=(await seats_left(t) or 0) if t else 0)


@router.get("/caronas", response_model=List[CaronaAdmin])
async def list_caronas():
    docs = await db.caronas.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    out = []
    for c in docs:
        t = await db.trips.find_one({"id": c["trip_id"]}, {"_id": 0}) or {}
        out.append(await _carona_admin(c, t))
    return out


@router.patch("/caronas/{carona_id}/decisao", response_model=CaronaAdmin)
async def decide_carona(carona_id: str, body: CaronaDecision, bg: BackgroundTasks):
    c = await db.caronas.find_one({"id": carona_id}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Pedido de carona não encontrado")
    trip = await db.trips.find_one({"id": c["trip_id"]}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Viagem não encontrada")
    status = "deferida" if body.acao == "deferir" else "indeferida"
    prev = c["status"]
    upd = {"status": status, "admin_obs": body.obs.strip(), "decided_at": datetime.now(timezone.utc)}
    result, updated_carona, updated_trip = await decide_carona_atomically(carona_id, upd)
    if result == "missing_carona":
        raise HTTPException(status_code=404, detail="Pedido de carona não encontrado")
    if result == "missing_trip":
        raise HTTPException(status_code=404, detail="Viagem não encontrada")
    if result == "trip_not_deferida":
        raise HTTPException(status_code=409, detail="Defira a viagem (com veículo e motorista) antes de deferir caronas")
    if result == "no_seats":
        raise HTTPException(status_code=409, detail="Não há vagas disponíveis nesta viagem")
    c, trip = updated_carona, updated_trip
    clean(c)
    bg.add_task(notify_carona_decision, dict(c), trip)
    if status == "deferida" or prev == "deferida":
        bg.add_task(send_driver_guide, trip["id"], "Guia atualizada: lista de caronas alterada", False)
        if status == "deferida":
            bg.add_task(send_sector_guide, trip["id"], "Carona deferida após alocação")
    return await _carona_admin(c, trip)


# ---------- Cadastros (genérico) ----------
def _crud(name: str, coll: str, In, Out):
    @router.get(f"/{name}", response_model=List[Out])
    async def _list():
        return await db[coll].find({}, {"_id": 0}).sort([("nome", 1), ("modelo", 1)]).to_list(1000)

    @router.post(f"/{name}", response_model=Out, status_code=201)
    async def _create(body: In):
        obj = Out(**body.model_dump())
        await db[coll].insert_one(obj.model_dump())
        return obj

    @router.put(f"/{name}/{{item_id}}", response_model=Out)
    async def _update(item_id: str, body: In):
        res = await db[coll].update_one({"id": item_id}, {"$set": body.model_dump()})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Registro não encontrado")
        return Out(id=item_id, **body.model_dump())

    @router.delete(f"/{name}/{{item_id}}")
    async def _delete(item_id: str):
        res = await db[coll].delete_one({"id": item_id})
        if not res.deleted_count:
            raise HTTPException(status_code=404, detail="Registro não encontrado")
        return {"ok": True}


_crud("vehicles", "vehicles", VehicleIn, Vehicle)
_crud("drivers", "drivers", DriverIn, Driver)
_crud("diretorias", "diretorias", DiretoriaIn, Diretoria)
