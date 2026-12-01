"""Pre-scaffolded pytest fixtures for the FastAPI backend.

Tests hit the live uvicorn process managed by supervisor (not an in-process ASGI app), so
the app under test is the same one the frontend and Playwright see. Do NOT re-create this
file — add app-specific fixtures below the marker at the bottom.
"""

import os
from pathlib import Path

import httpx
import pytest
import pytest_asyncio

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8001")
API_URL = f"{BACKEND_URL}/api"


def api_url(path: str = "") -> str:
    """Absolute URL for an /api route: api_url("/status") -> http://localhost:8001/api/status."""
    return f"{API_URL}{path}"


@pytest.fixture(scope="session")
def backend_url() -> str:
    return BACKEND_URL


@pytest.fixture
def client():
    """Sync httpx client rooted at /api — the default for endpoint tests.

    Example:
        def test_status(client):
            assert client.get("/status").status_code == 200
    """
    with httpx.Client(base_url=API_URL, timeout=30.0) as c:
        yield c


@pytest_asyncio.fixture
async def aclient():
    """Async variant, for tests that also await motor/backend helpers directly."""
    async with httpx.AsyncClient(base_url=API_URL, timeout=30.0) as c:
        yield c


# --- app-specific fixtures below this line ---
import os as _os
from datetime import datetime, timedelta


def _future_date(days: int = 10) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


@pytest.fixture
def admin_client():
    """httpx client authenticated as admin (cookie-based)."""
    with httpx.Client(base_url=API_URL, timeout=30.0) as c:
        r = c.post("/auth/login", json={"password": _os.environ.get("ADMIN_PASSWORD", "SreFrota@2026")})
        assert r.status_code == 200, r.text
        # httpx's cookiejar withholds Secure-flagged cookies on plain http:// — re-set it without
        # the secure attribute so the client actually sends it on subsequent http requests.
        token = r.cookies.get("sre_admin")
        c.cookies.set("sre_admin", token)
        yield c


@pytest.fixture
def diretoria_nome(client):
    r = client.get("/diretorias")
    assert r.status_code == 200
    data = r.json()
    assert data, "no diretorias seeded"
    return data[0]["nome"]


def base_trip_payload(diretoria: str, **overrides) -> dict:
    payload = {
        "solicitante_nome": "tscheck-solicitante",
        "solicitante_email": "tscheck.solicitante@example.com",
        "solicitante_celular": "(31) 99999-0000",
        "setor": "tscheck-setor",
        "ramal": "1234",
        "diretoria": diretoria,
        "tipo": "Rotina",
        "data_servico": _future_date(10),
        "data_saida": _future_date(10),
        "hora_saida": "08:00",
        "hora_retorno": "18:00",
        "roteiro": "Ida e volta",
        "motorista_aguarda": False,
        "passageiros": 1,
        "destinos": [{"municipio": "Belo Horizonte", "local": "Escola X", "endereco": "Rua A, 1"}],
        "observacoes": "Observação de teste",
        "objetivo": "tscheck objetivo",
    }
    payload.update(overrides)
    return payload
