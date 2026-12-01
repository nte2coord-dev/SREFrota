"""Criterion: Painel 01 Solicitante has Celular (required), Setor (required), Ramal (optional)."""
from .conftest import base_trip_payload


def test_trip_requires_celular_and_setor(client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome)
    del payload["solicitante_celular"]
    del payload["setor"]
    r = client.post("/trips", json=payload)
    assert r.status_code == 422, r.text


def test_trip_create_and_admin_detail_show_contact_fields(client, admin_client, diretoria_nome):
    payload = base_trip_payload(
        diretoria_nome,
        solicitante_nome="tscheck-painel01",
        solicitante_celular="(31) 98888-1234",
        setor="tscheck-setor-financeiro",
        ramal="4321",
    )
    r = client.post("/trips", json=payload)
    assert r.status_code == 201, r.text
    trip = r.json()
    assert trip["protocolo"].startswith("SRE-")
    assert trip["solicitante_celular"] == "(31) 98888-1234"
    assert trip["setor"] == "tscheck-setor-financeiro"
    assert trip["ramal"] == "4321"

    r2 = admin_client.get("/admin/trips", params={"status": "pendente"})
    assert r2.status_code == 200, r2.text
    found = [t for t in r2.json() if t["protocolo"] == trip["protocolo"]]
    assert found, "created trip not found in admin trip list"
    admin_trip = found[0]
    assert admin_trip["setor"] == "tscheck-setor-financeiro"
    assert admin_trip["solicitante_celular"] == "(31) 98888-1234"
    assert admin_trip["ramal"] == "4321"


def test_trip_optional_ramal_defaults_empty(client, diretoria_nome):
    payload = base_trip_payload(diretoria_nome, solicitante_nome="tscheck-sem-ramal")
    del payload["ramal"]
    r = client.post("/trips", json=payload)
    assert r.status_code == 201, r.text
    assert r.json()["ramal"] == ""
