"""Criterion: Carona data appears in trip records and driver guide
(admin trip detail lists caronas with nome/celular/e-mail/status; /guia/{tripId} lists approved caronas)."""
from .conftest import base_trip_payload


def test_carona_requires_requester_sector(client):
    response = client.post("/caronas", json={
        "trip_id": "unused-trip", "nome": "tscheck-carona-no-sector", "celular": "(31) 96666-0000",
        "email": "tscheck.carona.no.sector@example.com",
    })
    assert response.status_code == 422
    assert response.json()["detail"] == "Informe o setor do solicitante"


def test_trip_additional_servers_are_returned_to_admin_and_guide(client, admin_client, diretoria_nome):
    servers = [{
        "nome": "tscheck-servidor-acompanhante",
        "celular": "(31) 98888-1212",
        "email": "tscheck.servidor.acompanhante@example.com",
        "setor": "tscheck-setor-acompanhante",
    }]
    payload = base_trip_payload(
        diretoria_nome,
        solicitante_nome="tscheck-trip-with-server",
        passageiros=2,
        servidores=servers,
    )
    response = client.post("/trips", json=payload)

    assert response.status_code == 201, response.text
    trip = response.json()
    assert trip["servidores"] == servers
    assert trip["observacoes"] == "Observação de teste"

    admin_trips = admin_client.get("/admin/trips", params={"status": "pendente"}).json()
    found = next(item for item in admin_trips if item["id"] == trip["id"])
    assert found["servidores"] == servers
    assert found["observacoes"] == "Observação de teste"

    guide_response = admin_client.get(f"/admin/trips/{trip['id']}/guia")
    assert guide_response.status_code == 200, guide_response.text
    assert guide_response.json()["trip"]["servidores"] == servers
    assert guide_response.json()["trip"]["observacoes"] == "Observação de teste"


def test_carona_without_observations_is_reserved_and_appears_in_guide(client, admin_client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-guide-trip", passageiros=1)
    trip = client.post("/trips", json=payload).json()

    vehicles = admin_client.get("/admin/vehicles").json()
    drivers = admin_client.get("/admin/drivers").json()
    vehicle = next(v for v in vehicles if v["ativo"] and v["vagas"] >= 2)
    driver = next(d for d in drivers if d["ativo"])
    r_defer = admin_client.patch(f"/admin/trips/{trip['id']}/decisao", json={
        "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver["id"], "obs": "",
    })
    assert r_defer.status_code == 200, r_defer.text

    carona_payload = {
        "trip_id": trip["id"], "nome": "tscheck-carona-guide", "celular": "(31) 96666-0000",
        "email": "tscheck.carona.guide@example.com", "diretoria": diretoria_nome,
        "setor": "tscheck-setor-carona", "motivo": "",
    }
    carona = client.post("/caronas", json=carona_payload).json()
    assert carona["status"] == "deferida"

    # The automatic reservation appears in the trip admin detail.
    admin_trips = admin_client.get("/admin/trips", params={"status": "deferida"}).json()
    found = next(t for t in admin_trips if t["id"] == trip["id"])
    c_brief = next(c for c in found["caronas"] if c["protocolo"] == carona["protocolo"])
    assert c_brief["nome"] == "tscheck-carona-guide"
    assert c_brief["celular"] == "(31) 96666-0000"
    assert c_brief["email"] == "tscheck.carona.guide@example.com"
    assert c_brief["setor"] == "tscheck-setor-carona"
    assert c_brief["status"] == "deferida"

    # Guide only lists approved (deferida) caronas, with contact info.
    r_guide = admin_client.get(f"/admin/trips/{trip['id']}/guia")
    assert r_guide.status_code == 200, r_guide.text
    guide = r_guide.json()
    g_carona = next(c for c in guide["caronas"] if c["protocolo"] == carona["protocolo"])
    assert g_carona["nome"] == "tscheck-carona-guide"
    assert g_carona["celular"] == "(31) 96666-0000"
    assert g_carona["email"] == "tscheck.carona.guide@example.com"


def test_carona_with_observations_waits_for_admin_decision(client, admin_client, diretoria_nome):
    trip = client.post("/trips", json=base_trip_payload(
        diretoria_nome, solicitante_nome="tscheck-carona-with-observations",
    )).json()
    vehicles = admin_client.get("/admin/vehicles").json()
    drivers = admin_client.get("/admin/drivers").json()
    vehicle = next(v for v in vehicles if v["ativo"] and v["vagas"] >= 2)
    driver = next(d for d in drivers if d["ativo"])
    decision = admin_client.patch(f"/admin/trips/{trip['id']}/decisao", json={
        "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver["id"], "obs": "",
    })
    assert decision.status_code == 200, decision.text

    response = client.post("/caronas", json={
        "trip_id": trip["id"], "nome": "tscheck-carona-com-obs", "celular": "(31) 96666-1000",
        "email": "tscheck.carona.obs@example.com", "diretoria": diretoria_nome,
        "setor": "tscheck-setor-carona", "motivo": "Preciso sair em outro endereço",
    })
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pendente"

    approve = admin_client.patch(
        f"/admin/caronas/{response.json()['id']}/decisao",
        json={"acao": "deferir", "obs": ""},
    )
    assert approve.status_code == 200, approve.text
    assert approve.json()["status"] == "deferida"


def test_unobserved_pending_carona_is_reserved_after_trip_allocation(client, admin_client, diretoria_nome):
    trip = client.post("/trips", json=base_trip_payload(
        diretoria_nome, solicitante_nome="tscheck-carona-queued-allocation",
    )).json()
    response = client.post("/caronas", json={
        "trip_id": trip["id"], "nome": "tscheck-carona-queued", "celular": "(31) 96666-2000",
        "email": "tscheck.carona.queued@example.com", "diretoria": diretoria_nome,
        "setor": "tscheck-setor-carona", "motivo": "",
    })
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pendente"

    vehicles = admin_client.get("/admin/vehicles").json()
    drivers = admin_client.get("/admin/drivers").json()
    vehicle = next(v for v in vehicles if v["ativo"] and v["vagas"] >= 2)
    driver = next(d for d in drivers if d["ativo"])
    decision = admin_client.patch(f"/admin/trips/{trip['id']}/decisao", json={
        "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver["id"], "obs": "",
    })
    assert decision.status_code == 200, decision.text
    carona = next(c for c in decision.json()["caronas"] if c["id"] == response.json()["id"])
    assert carona["status"] == "deferida"
