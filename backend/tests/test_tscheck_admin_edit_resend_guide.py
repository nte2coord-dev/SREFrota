"""Criterion: Admin can edit trip date/times and resend guide."""
from datetime import timedelta
from .conftest import base_trip_payload, _future_date


def test_admin_edit_trip_details_and_resend_guide(client, admin_client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-edit-trip", passageiros=1)
    trip = client.post("/trips", json=payload).json()

    vehicles = admin_client.get("/admin/vehicles").json()
    drivers = admin_client.get("/admin/drivers").json()
    vehicle = next(v for v in vehicles if v["ativo"] and v["vagas"] >= 2)
    driver_no_email = next((d for d in drivers if d["ativo"] and not d.get("email")), None)

    r_driver = admin_client.post("/admin/drivers", json={
        "nome": "tscheck-driver-edit-resend", "telefone": "", "email": "tscheck.driver.resend@example.com",
        "cnh": "", "ativo": True,
    })
    assert r_driver.status_code == 201, r_driver.text
    driver_with_email = r_driver.json()

    r_defer = admin_client.patch(f"/admin/trips/{trip['id']}/decisao", json={
        "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver_with_email["id"], "obs": "",
    })
    assert r_defer.status_code == 200, r_defer.text

    new_date = _future_date(12)
    r_edit = admin_client.patch(f"/admin/trips/{trip['id']}/detalhes", json={
        "data_saida": new_date, "hora_saida": "09:30", "hora_retorno": "17:00",
        "motorista_aguarda": True, "admin_obs": "tscheck alterado",
    })
    assert r_edit.status_code == 200, r_edit.text
    updated = r_edit.json()
    assert updated["data_saida"] == new_date
    assert updated["hora_saida"] == "09:30"
    assert updated["hora_retorno"] == "17:00"
    assert updated["motorista_aguarda"] is True

    r_resend = admin_client.post(f"/admin/trips/{trip['id']}/guia/enviar")
    assert r_resend.status_code == 200, r_resend.text
    assert r_resend.json()["ok"] is True

    if driver_no_email:
        trip2 = client.post("/trips", json=base_trip_payload(diretoria_nome, solicitante_nome="tscheck-edit-trip-noemail")).json()
        r_defer2 = admin_client.patch(f"/admin/trips/{trip2['id']}/decisao", json={
            "acao": "deferir", "vehicle_id": vehicle["id"], "driver_id": driver_no_email["id"], "obs": "",
        })
        assert r_defer2.status_code == 200, r_defer2.text
        r_resend2 = admin_client.post(f"/admin/trips/{trip2['id']}/guia/enviar")
        assert r_resend2.status_code == 400, r_resend2.text

    r_del = admin_client.delete(f"/admin/drivers/{driver_with_email['id']}")
    assert r_del.status_code == 200, r_del.text
