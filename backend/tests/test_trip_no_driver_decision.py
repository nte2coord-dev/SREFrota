from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks, HTTPException

import routers.admin as admin
from models.fleet import TripDecision


@pytest.mark.asyncio
async def test_admin_requires_driver_even_with_named_external_conductor(monkeypatch):
    trip = {
        "id": "trip-without-fleet-driver",
        "status": "pendente",
        "motorista_necessario": False,
        "condutor_nome": "Condutor credenciado",
        "passageiros": 4,
    }
    class Trips:
        async def find_one(self, _query, _projection):
            return trip

    class Vehicles:
        async def find_one(self, _query, _projection):
            return {"id": "vehicle-1", "vagas": 5}

    monkeypatch.setattr(admin, "db", SimpleNamespace(trips=Trips(), vehicles=Vehicles()))
    atomic_decision = AsyncMock(
        return_value=("updated", trip)
    )
    monkeypatch.setattr(admin, "update_trip_decision_atomically", atomic_decision)

    with pytest.raises(HTTPException) as error:
        await admin.decide_trip(
            "trip-without-fleet-driver",
            TripDecision(acao="deferir", vehicle_id="vehicle-1"),
            BackgroundTasks(),
        )

    assert error.value.status_code == 400
    assert not atomic_decision.await_count
