"""Criterion: Driver registry has E-mail field; invalid e-mail rejected (422)."""


def test_driver_invalid_email_rejected(admin_client):
    r = admin_client.post("/admin/drivers", json={
        "nome": "tscheck-driver-invalid", "telefone": "", "email": "not-an-email", "cnh": "", "ativo": True,
    })
    assert r.status_code == 422, r.text


def test_driver_valid_email_accepted(admin_client):
    r = admin_client.post("/admin/drivers", json={
        "nome": "tscheck-driver-valid", "telefone": "(31) 90000-0000",
        "email": "tscheck.driver.valid@example.com", "cnh": "99999999999", "ativo": True,
    })
    assert r.status_code == 201, r.text
    driver = r.json()
    assert driver["email"] == "tscheck.driver.valid@example.com"

    r_del = admin_client.delete(f"/admin/drivers/{driver['id']}")
    assert r_del.status_code == 200, r_del.text
