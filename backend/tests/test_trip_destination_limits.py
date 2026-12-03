import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import lib.fleet as fleet
import routers.admin as admin
import routers.public as public_router
from pydantic import ValidationError
from fastapi import BackgroundTasks

from models.fleet import CaronaDecision, TripCreate, VehicleIn
from lib.fleet import setor_guia_tipo


def valid_trip_payload(destinos: list[dict]) -> dict:
    return {
        "solicitante_nome": "Teste",
        "solicitante_email": "teste@example.com",
        "solicitante_celular": "(31) 99999-0000",
        "setor": "NTE",
        "diretoria": "Gabinete",
        "tipo": "Rotina",
        "data_servico": "2099-11-23",
        "data_saida": "2099-11-23",
        "hora_saida": "08:00",
        "hora_retorno": "17:00",
        "roteiro": "Ida e volta",
        "motorista_aguarda": False,
        "passageiros": 1,
        "destinos": destinos,
        "objetivo": "Visita técnica",
    }


def destination(index: int, email: str = "") -> dict:
    return {
        "municipio": "Belo Horizonte",
        "local": f"Escola {index}",
        "endereco": f"Rua A, {index}",
        "email": email,
    }


def test_trip_accepts_ten_destinations_and_optional_school_email():
    trip = TripCreate(**valid_trip_payload([
        destination(index, "escola@example.com" if index == 1 else "")
        for index in range(1, 11)
    ]))

    assert len(trip.destinos) == 10
    assert str(trip.destinos[0].email) == "escola@example.com"
    assert trip.destinos[1].email is None


def test_trip_rejects_more_than_ten_destinations():
    with pytest.raises(ValidationError):
        TripCreate(**valid_trip_payload([
            destination(index) for index in range(1, 12)
        ]))


def test_trip_requires_one_server_record_per_additional_passenger():
    payload = valid_trip_payload([destination(1)])
    payload["passageiros"] = 3
    payload["servidores"] = [
        {
            "nome": "Servidor Um",
            "celular": "(31) 99999-1111",
            "email": "servidor.um@example.com",
            "setor": "Setor A",
        },
        {
            "nome": "Servidor Dois",
            "celular": "(31) 99999-2222",
            "email": "servidor.dois@example.com",
            "setor": "Setor B",
        },
    ]

    trip = TripCreate(**payload)

    assert len(trip.servidores) == trip.passageiros - 1
    assert trip.servidores[0].nome == "Servidor Um"
    assert trip.servidores[1].setor == "Setor B"


def test_trip_allows_four_passengers_and_driver_not_required_with_named_conductor():
    payload = valid_trip_payload([destination(1)])
    payload["passageiros"] = 4
    payload["servidores"] = [
        {
            "nome": f"Servidor {index}",
            "celular": f"(31) 99999-000{index}",
            "email": f"servidor{index}@example.com",
            "setor": "Setor A",
        }
        for index in range(1, 4)
    ]
    payload["motorista_necessario"] = False
    payload["condutor_nome"] = "Condutor Credenciado"
    payload["servidor_local_embarque"] = "Servidor A — portaria da SRE"

    trip = TripCreate(**payload)

    assert trip.motorista_necessario is False
    assert trip.condutor_nome == "Condutor Credenciado"
    assert trip.servidor_local_embarque == "Servidor A — portaria da SRE"


def test_trip_rejects_more_than_four_passengers():
    payload = valid_trip_payload([destination(1)])
    payload["passageiros"] = 5
    payload["servidores"] = [
        {
            "nome": f"Servidor {index}",
            "celular": f"(31) 99999-00{index:02d}",
            "email": f"servidor{index}@example.com",
            "setor": "Setor A",
        }
        for index in range(1, 5)
    ]

    with pytest.raises(ValidationError):
        TripCreate(**payload)


@pytest.mark.parametrize(("passageiros", "approved_caronas", "expected"), [
    (2, 1, 1),
    (4, 0, 0),
])
@pytest.mark.asyncio
async def test_carpool_seats_subtract_request_passengers_from_five_seat_vehicle(
    monkeypatch, passageiros, approved_caronas, expected,
):
    class Caronas:
        async def count_documents(self, query):
            assert query == {"trip_id": "trip-1", "status": "deferida"}
            return approved_caronas

    monkeypatch.setattr(fleet, "db", SimpleNamespace(caronas=Caronas()))
    trip = {"id": "trip-1", "vehicle_id": "vehicle-1", "passageiros": passageiros}
    vehicle = {"id": "vehicle-1", "vagas": 5}

    available = await fleet.seats_left(trip, vehicle)

    assert available == expected


def test_vehicle_capacity_cannot_exceed_five_seats_including_driver():
    with pytest.raises(ValidationError):
        VehicleIn(placa="ABC-1D23", modelo="Carro de teste", vagas=6)


@pytest.mark.asyncio
async def test_driver_profile_lists_only_assigned_trips(monkeypatch):
    driver = {
        "id": "driver-1",
        "nome": "Motorista Teste",
        "telefone": "(31) 99999-1001",
        "email": "motorista@educacao.mg.gov.br",
        "cnh": "123456789",
        "ativo": True,
    }
    trip = {
        "id": "trip-1",
        "protocolo": "SRE-2099-0001",
        "status": "deferida",
        "tipo": "Rotina",
        "data_servico": "2099-11-25",
        "data_saida": "2099-11-25",
        "hora_saida": "08:00",
        "hora_retorno": "17:00",
        "roteiro": "Ida e volta",
        "motorista_aguarda": False,
        "solicitante_nome": "Solicitante",
        "solicitante_celular": "(31) 99999-0000",
        "diretoria": "Gabinete",
        "setor": "Gabinete",
        "objetivo": "Serviço externo",
        "destinos": [{"municipio": "Belo Horizonte", "local": "Escola Teste", "endereco": "Rua Teste, 1"}],
        "passageiros": 2,
        "driver_id": "driver-1",
        "vehicle_id": "vehicle-1",
    }

    class Drivers:
        async def find_one(self, _query, _projection):
            return driver

    class Trips:
        def find(self, _query, _projection):
            class Cursor:
                def sort(self, _sort):
                    return self

                async def to_list(self, _limit):
                    return [trip]

            return Cursor()

    class Vehicles:
        async def find_one(self, _query, _projection):
            return {"id": "vehicle-1", "modelo": "Fiat Cronos", "placa": "ABC-1D23", "vagas": 5, "ativo": True}

    monkeypatch.setattr(
        public_router,
        "db",
        SimpleNamespace(drivers=Drivers(), trips=Trips(), vehicles=Vehicles()),
    )

    profile = await public_router.get_driver_profile("MOTORISTA@educacao.mg.gov.br")
    trips = await public_router.get_driver_trips("MOTORISTA@educacao.mg.gov.br")

    assert profile["nome"] == "Motorista Teste"
    assert len(trips) == 1
    assert trips[0]["protocolo"] == "SRE-2099-0001"


def test_trip_requires_conductor_name_when_fleet_driver_is_not_needed():
    payload = valid_trip_payload([destination(1)])
    payload["motorista_necessario"] = False

    with pytest.raises(ValidationError, match="nome completo do condutor"):
        TripCreate(**payload)


@pytest.mark.parametrize(("passageiros", "servidores"), [
    (2, []),
    (3, [{"nome": "Servidor Um", "celular": "(31) 99999-1111",
          "email": "servidor.um@example.com", "setor": "Setor A"}]),
])
def test_trip_rejects_mismatched_server_records(passageiros, servidores):
    payload = valid_trip_payload([destination(1)])
    payload["passageiros"] = passageiros
    payload["servidores"] = servidores

    with pytest.raises(ValidationError):
        TripCreate(**payload)


@pytest.mark.parametrize("sector, expected", [
    ("pcontas", "pcontas"),
    ("Pcontas", "pcontas"),
    ("PContas", "pcontas"),
    ("PCONTAS", "pcontas"),
    ("prestação de contas", "pcontas"),
    ("Prestação de Contas", "pcontas"),
    ("PRESTAÇÃO DE CONTAS", "pcontas"),
    ("  NTE  ", "nte"),
    ("Núcleo de Tecnologia", "setor"),
    ("Prestação de serviços", "setor"),
    ("DIPE - Diretoria Pedagógica", "setor"),
    ("Gabinete", "setor"),
    ("", None),
])
def test_sector_guide_type_matches_requested_sector_variants(sector, expected):
    assert setor_guia_tipo(sector) == expected


@pytest.mark.asyncio
async def test_approved_carona_schedules_sector_guide_and_updated_driver_guide(monkeypatch):
    carona = {
        "id": "carona-id",
        "trip_id": "trip-id",
        "status": "pendente",
    }
    trip = {
        "id": "trip-id",
        "status": "deferida",
        "setor": "NTE",
    }

    class Caronas:
        async def find_one(self, _query, _projection):
            return carona

        async def update_one(self, _query, update):
            carona.update(update["$set"])
            return SimpleNamespace(modified_count=1)

    class Trips:
        async def find_one(self, _query, _projection):
            return trip

    monkeypatch.setattr(admin, "db", SimpleNamespace(caronas=Caronas(), trips=Trips()))
    monkeypatch.setattr(admin, "decide_carona_atomically", AsyncMock(return_value=(
        "updated",
        {**carona, "status": "deferida", "admin_obs": "", "decided_at": None},
        trip,
    )))
    monkeypatch.setattr(admin, "_carona_admin", AsyncMock(return_value={"ok": True}))

    bg = BackgroundTasks()
    await admin.decide_carona(
        "carona-id",
        CaronaDecision(acao="deferir"),
        bg,
    )

    task_names = [task.func.__name__ for task in bg.tasks]
    assert "notify_carona_decision" in task_names
    assert "send_driver_guide" in task_names
    assert "send_sector_guide" in task_names
    sector_task = next(task for task in bg.tasks if task.func.__name__ == "send_sector_guide")
    assert sector_task.args == ("trip-id", "Carona deferida após alocação")


@pytest.mark.asyncio
async def test_pcontas_guide_is_emailed_to_applicant_and_admin(monkeypatch):
    trip = {
        "id": "trip-id",
        "setor": "Prestação de Contas",
        "protocolo": "SRE-2099-0001",
        "solicitante_nome": "Pessoa solicitante",
        "solicitante_email": "pcontas@example.com",
        "data_saida": "2099-11-23",
        "hora_saida": "08:00",
    }

    class Trips:
        async def find_one(self, _query):
            return trip

    send_email = AsyncMock()
    render_guide = AsyncMock(return_value="<html>confirmação de visita</html>")
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=Trips()))
    monkeypatch.setattr(fleet, "send_email", send_email)
    monkeypatch.setattr(fleet, "_guide_html", render_guide)
    monkeypatch.setattr(fleet, "ADMIN_EMAIL", "admin@example.com")

    await fleet.send_sector_guide("trip-id")

    assert [call.kwargs["to"] for call in send_email.await_args_list] == [
        "pcontas@example.com",
        "admin@example.com",
    ]
    assert "Confirmação de visita — Prestação de Contas" in send_email.await_args_list[0].kwargs["subject"]
    assert render_guide.await_args.kwargs["nte"] is True


@pytest.mark.asyncio
async def test_nte_guide_is_emailed_to_applicant_and_admin(monkeypatch):
    trip = {
        "id": "nte-trip-id",
        "setor": "NTE",
        "protocolo": "SRE-2099-0002",
        "solicitante_nome": "Solicitante NTE",
        "solicitante_email": "nte@educacao.mg.gov.br",
        "data_saida": "2099-11-23",
        "hora_saida": "08:00",
    }

    class Trips:
        async def find_one(self, _query):
            return trip

    send_email = AsyncMock()
    render_guide = AsyncMock(return_value="<html>guia NTE</html>")
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=Trips()))
    monkeypatch.setattr(fleet, "send_email", send_email)
    monkeypatch.setattr(fleet, "_guide_html", render_guide)
    monkeypatch.setattr(fleet, "ADMIN_EMAIL", "admin@example.com")

    await fleet.send_sector_guide("nte-trip-id", "Carona deferida após alocação")

    assert [call.kwargs["to"] for call in send_email.await_args_list] == [
        "nte@educacao.mg.gov.br",
        "admin@example.com",
    ]
    assert "Guia NTE" in send_email.await_args_list[0].kwargs["subject"]
    assert render_guide.await_args.kwargs["nte"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("sector", [
    "Gabinete",
    "DIPE - Diretoria Pedagógica",
])
async def test_general_sector_guide_is_emailed_to_applicant_and_admin(monkeypatch, sector):
    trip = {
        "id": f"{sector}-trip-id",
        "setor": sector,
        "protocolo": "SRE-2099-0003",
        "solicitante_nome": "Solicitante geral",
        "solicitante_email": "solicitante@educacao.mg.gov.br",
        "data_saida": "2099-11-23",
        "hora_saida": "08:00",
    }

    class Trips:
        async def find_one(self, _query):
            return trip

    send_email = AsyncMock()
    render_guide = AsyncMock(return_value="<html>guia geral</html>")
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=Trips()))
    monkeypatch.setattr(fleet, "send_email", send_email)
    monkeypatch.setattr(fleet, "_guide_html", render_guide)
    monkeypatch.setattr(fleet, "ADMIN_EMAIL", "admin@example.com")

    await fleet.send_sector_guide(trip["id"], "Solicitação registrada")

    assert [call.kwargs["to"] for call in send_email.await_args_list] == [
        "solicitante@educacao.mg.gov.br",
        "admin@example.com",
    ]
    assert sector in send_email.await_args_list[0].kwargs["subject"]
    assert render_guide.await_args.kwargs["nte"] is True
