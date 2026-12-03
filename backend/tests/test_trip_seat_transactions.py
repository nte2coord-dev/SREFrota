import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks, HTTPException

import lib.fleet as fleet
import routers.admin as admin
from models.fleet import TripStatusUpdate


class FakeSession:
    def __init__(self, lock):
        self.lock = lock

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def with_transaction(self, callback):
        async with self.lock:
            return await callback(self)


class FakeClient:
    def __init__(self):
        self.lock = asyncio.Lock()

    async def start_session(self):
        return FakeSession(self.lock)


class FakeCollection:
    def __init__(self, documents):
        self.documents = documents

    @staticmethod
    def _matches(document, query):
        for key, expected in query.items():
            actual = document.get(key)
            if isinstance(expected, dict) and "$in" in expected:
                if actual not in expected["$in"]:
                    return False
            elif actual != expected:
                return False
        return True

    async def find_one(self, query, _projection=None, **_kwargs):
        return next((doc.copy() for doc in self.documents if self._matches(doc, query)), None)

    async def count_documents(self, query, **_kwargs):
        return sum(self._matches(doc, query) for doc in self.documents)

    async def update_one(self, query, update, **_kwargs):
        document = next((doc for doc in self.documents if self._matches(doc, query)), None)
        if not document:
            return SimpleNamespace(matched_count=0, modified_count=0)
        for key, value in update.get("$inc", {}).items():
            document[key] = document.get(key, 0) + value
        document.update(update.get("$set", {}))
        return SimpleNamespace(matched_count=1, modified_count=1)

    async def insert_one(self, document, **_kwargs):
        self.documents.append(document.copy())


@pytest.mark.asyncio
async def test_concurrent_carona_requests_cannot_overbook_last_seat(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "deferida",
        "vehicle_id": "vehicle-1",
        "passageiros": 1,
    }])
    caronas = FakeCollection([])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 3}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips, caronas=caronas, vehicles=vehicles))
    monkeypatch.setattr(fleet, "client", FakeClient())

    async def request(email):
        return await fleet.create_carona_atomically({
            "id": email,
            "trip_id": "trip-1",
            "email": email,
            "motivo": "",
            "status": "pendente",
        })

    results = await asyncio.gather(request("first@example.com"), request("second@example.com"))

    assert sorted(result[0] for result in results) == ["created", "no_seats"]
    assert sum(carona["status"] == "deferida" for carona in caronas.documents) == 1


@pytest.mark.asyncio
async def test_manual_request_is_rejected_when_deferred_trip_is_full(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "deferida",
        "vehicle_id": "vehicle-1",
        "passageiros": 1,
    }])
    caronas = FakeCollection([])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 2}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips, caronas=caronas, vehicles=vehicles))
    monkeypatch.setattr(fleet, "client", FakeClient())

    result = await fleet.create_carona_atomically({
        "id": "carona-1",
        "trip_id": "trip-1",
        "email": "manual@example.com",
        "motivo": "Preciso de outro horário",
        "status": "pendente",
    })

    assert result[0] == "no_seats"
    assert caronas.documents == []


@pytest.mark.asyncio
async def test_concurrent_admin_decisions_cannot_approve_past_capacity(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "deferida",
        "vehicle_id": "vehicle-1",
        "passageiros": 1,
    }])
    caronas = FakeCollection([
        {"id": "carona-1", "trip_id": "trip-1", "status": "pendente"},
        {"id": "carona-2", "trip_id": "trip-1", "status": "pendente"},
    ])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 3}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips, caronas=caronas, vehicles=vehicles))
    monkeypatch.setattr(fleet, "client", FakeClient())

    async def approve(carona_id):
        return await fleet.decide_carona_atomically(
            carona_id,
            {"status": "deferida"},
        )

    results = await asyncio.gather(approve("carona-1"), approve("carona-2"))

    assert sorted(result[0] for result in results) == ["no_seats", "updated"]
    assert sum(carona["status"] == "deferida" for carona in caronas.documents) == 1


def test_direct_trip_status_update_cannot_defer():
    with pytest.raises(ValueError):
        TripStatusUpdate(status="deferida")


@pytest.mark.asyncio
async def test_admin_status_route_rejects_invalid_completion_transition(monkeypatch):
    trip = {"id": "trip-1", "status": "pendente"}

    class Trips:
        async def find_one(self, _query, _projection):
            return trip

    monkeypatch.setattr(admin, "db", SimpleNamespace(trips=Trips()))
    monkeypatch.setattr(admin, "transition_trip_atomically", AsyncMock(
        return_value=("invalid_transition", trip)
    ))

    with pytest.raises(HTTPException) as error:
        await admin.update_trip_status(
            "trip-1",
            TripStatusUpdate(status="concluida"),
            BackgroundTasks(),
        )

    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_transition_to_deferida_requires_vehicle_and_driver(monkeypatch):
    trips = FakeCollection([{"id": "trip-1", "status": "indeferida", "passageiros": 1}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips))
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically("trip-1", "deferida")

    assert result == "missing_vehicle"
    assert trip is None


@pytest.mark.asyncio
async def test_transition_to_deferida_requires_assigned_driver(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "indeferida",
        "vehicle_id": "vehicle-1",
        "passageiros": 1,
    }])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 5}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips, vehicles=vehicles))
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically("trip-1", "deferida")

    assert result == "driver_required"
    assert trip is None


@pytest.mark.asyncio
async def test_transition_to_deferida_requires_driver_even_with_named_conductor(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "indeferida",
        "vehicle_id": "vehicle-1",
        "motorista_necessario": False,
        "condutor_nome": "Condutor credenciado",
        "passageiros": 1,
    }])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 5}])
    drivers = FakeCollection([])
    caronas = FakeCollection([])
    monkeypatch.setattr(
        fleet,
        "db",
        SimpleNamespace(trips=trips, vehicles=vehicles, drivers=drivers, caronas=caronas),
    )
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically("trip-1", "deferida")

    assert result == "driver_required"
    assert trip is None


@pytest.mark.asyncio
async def test_transition_to_deferida_accepts_assigned_driver(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "indeferida",
        "vehicle_id": "vehicle-1",
        "passageiros": 1,
    }])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 5}])
    drivers = FakeCollection([{"id": "driver-1"}])
    caronas = FakeCollection([])
    monkeypatch.setattr(
        fleet,
        "db",
        SimpleNamespace(
            trips=trips, vehicles=vehicles, drivers=drivers, caronas=caronas
        ),
    )
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically(
        "trip-1",
        "deferida",
        {"driver_id": "driver-1"},
    )

    assert result == "updated"
    assert trip["status"] == "deferida"
    assert trip["driver_id"] == "driver-1"


@pytest.mark.asyncio
async def test_transition_to_deferida_rejects_missing_assigned_driver(monkeypatch):
    trips = FakeCollection([{
        "id": "trip-1",
        "status": "indeferida",
        "vehicle_id": "vehicle-1",
        "motorista_necessario": False,
        "condutor_nome": None,
        "passageiros": 1,
    }])
    vehicles = FakeCollection([{"id": "vehicle-1", "vagas": 5}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips, vehicles=vehicles))
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically("trip-1", "deferida")

    assert result == "driver_required"
    assert trip is None


@pytest.mark.asyncio
async def test_terminal_trip_cannot_transition_back_to_deferred(monkeypatch):
    trips = FakeCollection([{"id": "trip-1", "status": "concluida"}])
    monkeypatch.setattr(fleet, "db", SimpleNamespace(trips=trips))
    monkeypatch.setattr(fleet, "client", FakeClient())

    result, trip = await fleet.transition_trip_atomically("trip-1", "deferida")

    assert result == "invalid_transition"
    assert trip["status"] == "concluida"
