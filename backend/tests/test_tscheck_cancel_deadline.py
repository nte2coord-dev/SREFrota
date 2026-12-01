"""Criterion: Public cancel (protocolo + e-mail) allowed only until 16h of the day before departure;
cancelling a trip also cancels its caronas; wrong e-mail is rejected."""
from .conftest import base_trip_payload, _today


def test_cancel_future_trip_succeeds(client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-cancel-future")
    r = client.post("/trips", json=payload)
    assert r.status_code == 201, r.text
    trip = r.json()

    r_wrong = client.post("/cancelar", json={"protocolo": trip["protocolo"], "email": "wrong@example.com"})
    assert r_wrong.status_code == 404, r_wrong.text
    assert "não conferem" in r_wrong.json()["detail"]

    r_ok = client.post("/cancelar", json={"protocolo": trip["protocolo"], "email": trip["solicitante_email"]})
    assert r_ok.status_code == 200, r_ok.text
    body = r_ok.json()
    assert body["status"] == "cancelada"
    assert body["tipo"] == "viagem"


def test_cancel_trip_departing_today_is_past_deadline(client, diretoria_nome):
    """data_saida == today means the 16h-day-before deadline has already passed."""
    payload = base_trip_payload(
        diretoria_nome, solicitante_nome="tscheck-cancel-today",
        data_servico=_today(), data_saida=_today(),
    )
    r = client.post("/trips", json=payload)
    assert r.status_code == 201, r.text
    trip = r.json()

    r_cancel = client.post("/cancelar", json={"protocolo": trip["protocolo"], "email": trip["solicitante_email"]})
    assert r_cancel.status_code == 409, r_cancel.text
    assert "prazo de cancelamento" in r_cancel.json()["detail"]
    assert "já encerrou" in r_cancel.json()["detail"]


def test_cancelling_trip_cancels_its_caronas(client, admin_client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-cancel-cascade", passageiros=1)
    r = client.post("/trips", json=payload)
    trip = r.json()

    vehicles = admin_client.get("/admin/vehicles").json()
    drivers = admin_client.get("/admin/drivers").json()
    vehicle = next(v for v in vehicles if v["ativo"] and v["vagas"] >= 2)
    driver = next(d for d in drivers if d["ativo"])
    r_defer = admin_client.patch(f"/admin/trips/{trip['id']}/decisao", json={
        "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver["id"], "obs": "",
    })
    assert r_defer.status_code == 200, r_defer.text

    r_carona = client.post("/caronas", json={
        "trip_id": trip["id"], "nome": "tscheck-carona-cascade", "celular": "(31) 97777-0000",
        "email": "tscheck.carona.cascade@example.com", "diretoria": diretoria_nome,
        "setor": "tscheck-setor-carona", "motivo": "",
    })
    assert r_carona.status_code == 201, r_carona.text
    carona = r_carona.json()

    r_cancel = client.post("/cancelar", json={"protocolo": trip["protocolo"], "email": trip["solicitante_email"]})
    assert r_cancel.status_code == 200, r_cancel.text

    r_track = client.get("/acompanhar", params={"q": carona["protocolo"]})
    assert r_track.status_code == 200
    track_caronas = r_track.json()["caronas"]
    found = [c for c in track_caronas if c["protocolo"] == carona["protocolo"]]
    assert found and found[0]["status"] == "cancelada", "carona was not cascaded-cancelled with its trip"
