"""Criterion: Carona cannot be approved before the trip is deferida (API returns 409)."""
from .conftest import base_trip_payload


def test_carona_approve_blocked_while_trip_pending(client, admin_client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-carona-blocked")
    trip = client.post("/trips", json=payload).json()
    assert trip["status"] == "pendente"

    carona = client.post("/caronas", json={
        "trip_id": trip["id"], "nome": "tscheck-carona-early", "celular": "(31) 95555-0000",
        "email": "tscheck.carona.early@example.com", "diretoria": diretoria_nome,
        "setor": "tscheck-setor-carona", "motivo": "",
    }).json()

    r = admin_client.patch(f"/admin/caronas/{carona['id']}/decisao", json={"acao": "deferir", "obs": ""})
    assert r.status_code == 409, r.text
    assert "Defira a viagem" in r.json()["detail"]
