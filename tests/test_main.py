import pytest
from httpx import AsyncClient, ASGITransport

from backend.main import app


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_run_python_hello(client):
    resp = await client.post(
        "/api/run",
        data={"code": 'print("hello sandbox")', "language": "python"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == 0
    assert "hello sandbox" in data["stdout"]


@pytest.mark.asyncio
async def test_run_python_error(client):
    resp = await client.post(
        "/api/run",
        data={"code": "1/0", "language": "python"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] != 0
    assert "ZeroDivisionError" in data["stderr"]


@pytest.mark.asyncio
async def test_run_unsupported_language(client):
    resp = await client.post(
        "/api/run",
        data={"code": "print(1)", "language": "ruby"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == -1
    assert "Unsupported" in data["error"]


@pytest.mark.asyncio
async def test_run_timeout(client):
    resp = await client.post(
        "/api/run",
        data={"code": "while True: pass", "language": "python"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["timed_out"] is True


@pytest.mark.asyncio
async def test_run_restricted_builtins(client):
    resp = await client.post(
        "/api/run",
        data={"code": "open('/etc/passwd')", "language": "python"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] != 0
    assert "disabled" in data["stderr"].lower()
