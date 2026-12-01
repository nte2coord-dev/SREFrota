import hmac
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request, Response

from lib.auth import COOKIE, is_admin, make_token
from lib.dates import today_iso
from lib.db import db
from lib.fleet import (can_cancel, cancel_deadline, cancel_trip_caronas, clean, destino_label, next_protocol,
                       notify_cancelled, notify_carona_decision, notify_carona_received,
                       notify_trip_cancelled_to_riders, notify_trip_received, seats_left,
                       send_departure_alerts, send_driver_guide, reserve_unobserved_caronas)
from lib.fleet import has_sector_guide, send_sector_guide
from models.fleet import (CancelIn, CancelResult, Carona, CaronaIn, CronAck, Diretoria, DriverGuide, Escola,
                          GuideCarona, LoginIn, Me, RideOffer, TrackCarona, TrackResult, TrackTrip, Trip, TripCreate)

router = APIRouter()

# Lista oficial de escolas da SRE Metropolitana A (planilha enviada).
ESCOLAS = [Escola(**e) for e in json.loads((Path(__file__).parent.parent / "data" / "escolas.json").read_text(encoding="utf-8"))]
ESCOLAS.sort(key=lambda e: (e.municipio, e.nome))


# ---------- Auth ----------
@router.post("/auth/login", response_model=Me)
async def login(body: LoginIn, response: Response):
    if body.password != os.environ["ADMIN_PASSWORD"]:
        raise HTTPException(status_code=401, detail="Senha inválida")
    response.set_cookie(COOKIE, make_token(), httponly=True, samesite="lax", secure=True,
                        max_age=12 * 3600, path="/")
    return Me(admin=True)


@router.post("/auth/logout", response_model=Me)
async def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return Me(admin=False)


@router.get("/auth/me", response_model=Me)
async def me(request: Request):
    return Me(admin=is_admin(request))


# ---------- Público ----------
@router.get("/diretorias", response_model=List[Diretoria])
async def list_diretorias():
    return await db.diretorias.find({}, {"_id": 0}).sort("nome", 1).to_list(500)


# ---------- Perfil do motorista ----------
@router.get("/motoristas/perfil")
async def get_driver_profile(email: str = Query(min_length=3)):
    clean_email = email.strip().lower()
    driver = await db.drivers.find_one(
        {"email": {"$regex": f"^{re.escape(clean_email)}$", "$options": "i"}, "ativo": True},
        {"_id": 0},
    )
    if not driver:
        raise HTTPException(status_code=404, detail="Motorista não encontrado para este e-mail")
    return {
        "id": driver["id"],
        "nome": driver["nome"],
        "telefone": driver.get("telefone", ""),
        "email": driver.get("email", ""),
        "cnh": driver.get("cnh", ""),
        "ativo": driver.get("ativo", True),
    }


@router.get("/motoristas/viagens")
async def get_driver_trips(email: str = Query(min_length=3)):
    clean_email = email.strip().lower()
    driver = await db.drivers.find_one(
        {"email": {"$regex": f"^{re.escape(clean_email)}$", "$options": "i"}, "ativo": True},
        {"_id": 0},
    )
    if not driver:
        raise HTTPException(status_code=404, detail="Motorista não encontrado para este e-mail")
    trips = await db.trips.find(
        {"driver_id": driver["id"], "status": {"$in": ["pendente", "deferida", "concluida", "cancelada"]}},
        {"_id": 0},
    ).sort([("data_saida", -1), ("hora_saida", -1)]).to_list(500)
    out = []
    for trip in trips:
        clean(trip)
        vehicle = await db.vehicles.find_one({"id": trip.get("vehicle_id")}, {"_id": 0}) if trip.get("vehicle_id") else None
        out.append({
            "id": trip["id"],
            "protocolo": trip["protocolo"],
            "status": trip["status"],
            "tipo": trip["tipo"],
            "data_servico": trip["data_servico"],
            "data_saida": trip["data_saida"],
            "hora_saida": trip["hora_saida"],
            "hora_retorno": trip["hora_retorno"],
            "roteiro": trip["roteiro"],
            "motorista_aguarda": trip.get("motorista_aguarda", False),
            "solicitante_nome": trip["solicitante_nome"],
            "solicitante_celular": trip.get("solicitante_celular", ""),
            "diretoria": trip["diretoria"],
            "setor": trip.get("setor", ""),
            "objetivo": trip["objetivo"],
            "destinos": trip["destinos"],
            "passageiros": trip.get("passageiros", 1),
            "vehicle": vehicle,
        })
    return out


@router.get("/motoristas/guia/{trip_id}", response_model=DriverGuide)
async def get_driver_public_guide(trip_id: str, email: str = Query(min_length=3)):
    clean_email = email.strip().lower()
    driver = await db.drivers.find_one(
        {"email": {"$regex": f"^{re.escape(clean_email)}$", "$options": "i"}, "ativo": True},
        {"_id": 0},
    )
    if not driver:
        raise HTTPException(status_code=404, detail="Motorista não encontrado")
    trip = await db.trips.find_one(
        {"id": trip_id, "driver_id": driver["id"], "status": {"$in": ["deferida", "concluida"]}},
        {"_id": 0},
    )
    if not trip:
        raise HTTPException(status_code=404, detail="Guia não encontrada para este motorista")
    clean(trip)
    vehicle = await db.vehicles.find_one({"id": trip.get("vehicle_id")}, {"_id": 0}) if trip.get("vehicle_id") else None
    caronas = await db.caronas.find({"trip_id": trip_id, "status": "deferida"}, {"_id": 0}).to_list(100)
    return DriverGuide(
        trip=Trip(**trip),
        vehicle=vehicle,
        driver=driver,
        caronas=[GuideCarona(
            nome=c["nome"],
            diretoria=c.get("diretoria", ""),
            celular=c.get("celular", ""),
            email=c.get("email", ""),
            protocolo=c["protocolo"],
        ) for c in caronas],
        emitido_em=datetime.now(timezone.utc),
    )


@router.post("/trips", response_model=Trip, status_code=201)
async def create_trip(body: TripCreate, bg: BackgroundTasks):
    if body.data_saida < today_iso():
        raise HTTPException(status_code=400, detail="A data de saída não pode estar no passado")
    trip = Trip(**body.model_dump(), protocolo=await next_protocol("SRE"))
    doc = trip.model_dump()
    doc["solicitante_email"] = doc["solicitante_email"].lower()
    await db.trips.insert_one(doc)
    bg.add_task(notify_trip_received, clean(doc))
    if has_sector_guide(doc):
        bg.add_task(send_sector_guide, doc["id"])
    return trip


@router.get("/escolas", response_model=List[Escola])
async def list_escolas():
    return ESCOLAS


@router.get("/guia-setor/{protocolo}", response_model=DriverGuide)
@router.get("/guia-nte/{protocolo}", response_model=DriverGuide, include_in_schema=False)
async def nte_guide(protocolo: str, email: str = Query(min_length=3)):
    """Guia pública dos setores NTE/Prestação de Contas, protegida pelo e-mail do solicitante."""
    t = await db.trips.find_one({"protocolo": protocolo.strip().upper(),
                                 "solicitante_email": {"$regex": f"^{re.escape(email.strip())}$", "$options": "i"}}, {"_id": 0})
    if not t or not has_sector_guide(t):
        raise HTTPException(status_code=404, detail="Guia não encontrada para este protocolo e e-mail")
    clean(t)
    v = await db.vehicles.find_one({"id": t.get("vehicle_id")}, {"_id": 0}) if t.get("vehicle_id") else None
    d = await db.drivers.find_one({"id": t.get("driver_id")}, {"_id": 0}) if t.get("driver_id") else None
    cs = await db.caronas.find({"trip_id": t["id"], "status": "deferida"}, {"_id": 0}).to_list(100)
    return DriverGuide(trip=Trip(**t), vehicle=v, driver=d,
                       caronas=[GuideCarona(nome=c["nome"], diretoria=c.get("diretoria", ""), celular=c.get("celular", ""),
                                            email=c.get("email", ""), protocolo=c["protocolo"]) for c in cs],
                       emitido_em=datetime.now(timezone.utc))


@router.get("/caronas/disponiveis", response_model=List[RideOffer])
async def ride_offers():
    trips = await db.trips.find(
        {"status": {"$in": ["pendente", "deferida"]}, "data_saida": {"$gte": today_iso()}}, {"_id": 0}
    ).sort([("data_saida", 1), ("hora_saida", 1)]).to_list(500)
    out: list[RideOffer] = []
    for t in trips:
        v = await db.vehicles.find_one({"id": t.get("vehicle_id")}, {"_id": 0}) if t.get("vehicle_id") else None
        total = left = occupied = None
        if v and t["status"] == "deferida":
            total = max(v["vagas"] - 1, 0)
            left = await seats_left(t, v) or 0
            occupied = total - left
        out.append(RideOffer(
            trip_id=t["id"], protocolo=t["protocolo"], status=t["status"],
            solicitante_nome=t["solicitante_nome"], diretoria=t["diretoria"],
            data_saida=t["data_saida"], hora_saida=t["hora_saida"], hora_retorno=t["hora_retorno"],
            roteiro=t["roteiro"], objetivo=t["objetivo"], destinos=t["destinos"],
            veiculo=f"{v['modelo']} · {v['placa']}" if v and t["status"] == "deferida" else None,
            vagas_totais=total, vagas_ocupadas=occupied, vagas_disponiveis=left,
        ))
    return out


@router.post("/caronas", response_model=Carona, status_code=201)
async def request_ride(body: CaronaIn, bg: BackgroundTasks):
    if not body.setor.strip():
        raise HTTPException(status_code=422, detail="Informe o setor do solicitante")
    body.setor = body.setor.strip()
    body.motivo = body.motivo.strip()
    trip = await db.trips.find_one({"id": body.trip_id, "status": {"$in": ["pendente", "deferida"]}}, {"_id": 0})
    if not trip:
        raise HTTPException(status_code=404, detail="Viagem não encontrada ou indisponível")
    available = trip["status"] == "deferida" and (await seats_left(trip) or 0) > 0
    if trip["status"] == "deferida" and not available:
        raise HTTPException(status_code=409, detail="Não há vagas disponíveis nesta viagem")
    dup = await db.caronas.find_one({"trip_id": body.trip_id, "email": body.email.lower(),
                                     "status": {"$in": ["pendente", "deferida"]}})
    if dup:
        raise HTTPException(status_code=409, detail="Você já possui um pedido de carona para esta viagem")
    data = body.model_dump()
    data["email"] = data["email"].lower()
    auto_reserved = available and not body.motivo
    carona = Carona(
        **data,
        protocolo=await next_protocol("CAR"),
        status="deferida" if auto_reserved else "pendente",
        decided_at=datetime.now(timezone.utc) if auto_reserved else None,
    )
    doc = carona.model_dump()
    await db.caronas.insert_one(doc)
    bg.add_task(notify_carona_received, clean(doc), trip)
    if auto_reserved:
        bg.add_task(notify_carona_decision, clean(doc), trip)
        bg.add_task(send_driver_guide, trip["id"], "Guia atualizada: nova carona reservada", False)
        bg.add_task(send_sector_guide, trip["id"], "Carona reservada automaticamente")
    return carona


@router.get("/acompanhar", response_model=TrackResult)
async def track(q: str = Query(min_length=3)):
    q = q.strip()
    if "@" in q:
        rx = {"$regex": f"^{re.escape(q)}$", "$options": "i"}
        tq, cq = {"solicitante_email": rx}, {"email": rx}
    else:
        p = q.upper()
        tq, cq = {"protocolo": p}, {"protocolo": p}
    trips = await db.trips.find(tq, {"_id": 0}).sort("created_at", -1).to_list(100)
    caronas = await db.caronas.find(cq, {"_id": 0}).sort("created_at", -1).to_list(100)
    out_t = []
    for t in trips:
        clean(t)
        v = await db.vehicles.find_one({"id": t.get("vehicle_id")}) if t.get("vehicle_id") else None
        d = await db.drivers.find_one({"id": t.get("driver_id")}) if t.get("driver_id") else None
        out_t.append(TrackTrip(
            protocolo=t["protocolo"], solicitante_nome=t["solicitante_nome"], tipo=t["tipo"],
            data_saida=t["data_saida"], hora_saida=t["hora_saida"], hora_retorno=t["hora_retorno"],
            destinos=t["destinos"], status=t["status"], admin_obs=t.get("admin_obs", ""),
            veiculo=f"{v['modelo']} — {v['placa']}" if v else None,
            motorista=d["nome"] if d else None, created_at=t["created_at"],
            cancelavel_ate=cancel_deadline(t),
            pode_cancelar=t["status"] in ("pendente", "deferida") and can_cancel(t),
            guia_nte=has_sector_guide(t),
        ))
    out_c = []
    for c in caronas:
        clean(c)
        t = await db.trips.find_one({"id": c["trip_id"]}, {"_id": 0}) or {}
        out_c.append(TrackCarona(
            protocolo=c["protocolo"], nome=c["nome"], status=c["status"], admin_obs=c.get("admin_obs", ""),
            trip_protocolo=t.get("protocolo", ""), data_saida=t.get("data_saida", ""),
            hora_saida=t.get("hora_saida", ""), destino=destino_label(t) if t else "",
            created_at=c["created_at"],
            cancelavel_ate=cancel_deadline(t) if t else None,
            pode_cancelar=bool(t) and c["status"] in ("pendente", "deferida") and can_cancel(t),
        ))
    return TrackResult(trips=out_t, caronas=out_c)


@router.post("/cancelar", response_model=CancelResult)
async def cancel_request(body: CancelIn, bg: BackgroundTasks):
    """Cancelamento sem login: protocolo + e-mail cadastrado, até 16h do dia anterior à saída."""
    p = body.protocolo.strip().upper()
    email = body.email.lower()
    deadline_msg = "O prazo de cancelamento (até 16h do dia anterior à saída) já encerrou"
    if p.startswith("CAR-"):
        c = await db.caronas.find_one({"protocolo": p, "email": email}, {"_id": 0})
        if not c:
            raise HTTPException(status_code=404, detail="Protocolo e e-mail não conferem")
        if c["status"] not in ("pendente", "deferida"):
            raise HTTPException(status_code=409, detail=f"Este pedido já está {c['status']}")
        trip = await db.trips.find_one({"id": c["trip_id"]}, {"_id": 0})
        if trip and not can_cancel(trip):
            raise HTTPException(status_code=409, detail=deadline_msg)
        await db.caronas.update_one({"id": c["id"]}, {"$set": {"status": "cancelada"}})
        if trip:
            bg.add_task(notify_cancelled, "Carona", p, c["nome"], trip)
            if c["status"] == "deferida":
                bg.add_task(send_driver_guide, trip["id"], "Guia atualizada: um passageiro de carona cancelou")
        return CancelResult(protocolo=p, tipo="carona", status="cancelada")

    t = await db.trips.find_one({"protocolo": p, "solicitante_email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}}, {"_id": 0})
    if not t:
        raise HTTPException(status_code=404, detail="Protocolo e e-mail não conferem")
    if t["status"] not in ("pendente", "deferida"):
        raise HTTPException(status_code=409, detail=f"Esta solicitação já está {t['status']}")
    if not can_cancel(t):
        raise HTTPException(status_code=409, detail=deadline_msg)
    await db.trips.update_one({"id": t["id"]}, {"$set": {"status": "cancelada"}})
    bg.add_task(notify_cancelled, "Viagem", p, t["solicitante_nome"], t)
    bg.add_task(notify_trip_cancelled_to_riders, t, await cancel_trip_caronas(t))
    return CancelResult(protocolo=p, tipo="viagem", status="cancelada")


# ---------- Cron (plataforma) ----------
@router.post("/cron/alertas", response_model=CronAck)
async def cron_alerts(request: Request, bg: BackgroundTasks, authorization: str = Header(default=""),
                      x_webhook_id: str = Header(default="")):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    token = authorization[7:] if authorization.startswith("Bearer ") else ""
    if not secret or not token or not hmac.compare_digest(token, secret):
        raise HTTPException(status_code=401, detail="unauthorized")
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="invalid body")
    run_id = x_webhook_id or str(body.get("run_id") or "")
    if run_id:
        res = await db.cron_runs.update_one({"_id": run_id}, {"$setOnInsert": {"at": today_iso()}}, upsert=True)
        if not res.upserted_id:
            return CronAck(ok=True, duplicate=True)
    bg.add_task(send_departure_alerts)
    return CronAck(ok=True)
