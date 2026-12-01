from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks

import routers.admin as admin
from models.fleet import TripDecision


@pytest.mark.asyncio
async def test_admin_can_defer_trip_without_assigning_fleet_driver(monkeypatch):
    trip = {
        "id": "trip-without-fleet-driver",
        "status": "pendente",
        "motorista_necessario": False,
        "passageiros": 4,
    }
    updates = {}

    class Trips:
        async def find_one(self, _query, _projection):
            return trip

        async def update_one(self, _query, update):
            updates.update(update["$set"])
            return SimpleNamespace(modified_count=1)

    class Vehicles:
        async def find_one(self, _query, _projection):
            return {"id": "vehicle-1", "vagas": 5}

    class Drivers:
        async def find_one(self, *_args, **_kwargs):
            raise AssertionError("A fleet driver must not be queried for this request")

    monkeypatch.setattr(admin, "db", SimpleNamespace(trips=Trips(), vehicles=Vehicles(), drivers=Drivers()))
    monkeypatch.setattr(admin, "_trip_admin", AsyncMock(return_value=trip))

    result = await admin.decide_trip(
        "trip-without-fleet-driver",
        TripDecision(acao="deferir", vehicle_id="vehicle-1"),
        BackgroundTasks(),
    )

    assert result is trip
    assert updates["status"] == "deferida"
    assert updates["vehicle_id"] == "vehicle-1"
    assert updates["driver_id"] is None
