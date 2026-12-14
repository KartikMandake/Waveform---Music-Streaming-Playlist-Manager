from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

import waveform.main as main
from waveform.core.config import Settings
from waveform.core.health import check_dependencies


@pytest.fixture
def client(monkeypatch):
    resources = SimpleNamespace(close=AsyncMock(), settings=Settings())
    monkeypatch.setattr(main, "Resources", lambda settings: resources)
    monkeypatch.setattr("waveform.core.privacy.sweep_moods", AsyncMock(return_value=0))
    with TestClient(main.create_app()) as client:
        yield client
    resources.close.assert_awaited_once()


def test_liveness_does_not_require_dependencies(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["service"] == "waveform-api"


def test_request_ids_are_preserved_when_valid_and_replaced_when_invalid(client):
    assert client.get("/healthz", headers={"X-Request-ID": "demo-request-123"}).headers["X-Request-ID"] == "demo-request-123"
    invalid = client.get("/healthz", headers={"X-Request-ID": "unsafe value"}).headers["X-Request-ID"]
    assert len(invalid) == 32
    assert invalid != "unsafe value"


def test_readiness_returns_503_on_dependency_failure(client, monkeypatch):
    checks = {"redis": {"status": "unavailable", "detail": "redis is not ready"}}
    monkeypatch.setattr(main, "check_dependencies", AsyncMock(return_value=checks))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "checks": checks}
    assert client.get("/healthz").status_code == 200


def test_readiness_success_and_api_docs(client, monkeypatch):
    monkeypatch.setattr(main, "check_dependencies", AsyncMock(return_value={"redis": {"status": "ok", "detail": "connected"}}))
    assert client.get("/readyz").json()["status"] == "ready"
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "Waveform API"
    assert schema["servers"] == [{"url": "/api"}]


def test_cors_allowlist_rejects_unknown_origins(client):
    headers = {"Origin": "http://localhost:4173", "Access-Control-Request-Method": "POST"}
    allowed = client.options("/healthz", headers=headers)
    assert allowed.headers["Access-Control-Allow-Origin"] == headers["Origin"]
    rejected = client.options("/healthz", headers={**headers, "Origin": "https://untrusted.example"})
    assert rejected.status_code == 400
    assert "Access-Control-Allow-Origin" not in rejected.headers


@pytest.mark.asyncio
async def test_dependency_checks_probe_actual_clients_and_hide_sensitive_errors():
    @asynccontextmanager
    async def connection():
        yield SimpleNamespace(scalar=AsyncMock(return_value="0.8.0"))

    resources = SimpleNamespace(
        database=SimpleNamespace(connect=connection),
        redis=SimpleNamespace(ping=AsyncMock(return_value=True), get=AsyncMock(return_value=b"heartbeat")),
        storage=SimpleNamespace(head_bucket=Mock()),
        settings=Settings(),
    )
    checks = await check_dependencies(resources)
    assert all(check["status"] == "ok" for check in checks.values())
    resources.storage.head_bucket.assert_called_once_with(Bucket="waveform-media")
    resources.redis.ping.side_effect = RuntimeError("redis://sensitive:password@host")
    checks = await check_dependencies(resources)
    assert checks["redis"] == {"status": "unavailable", "detail": "redis is not ready"}
    assert "password" not in str(checks)


@pytest.mark.asyncio
async def test_missing_worker_heartbeat_is_not_reported_as_healthy():
    @asynccontextmanager
    async def connection():
        yield SimpleNamespace(scalar=AsyncMock(return_value="0.8.0"))

    resources = SimpleNamespace(
        database=SimpleNamespace(connect=connection),
        redis=SimpleNamespace(ping=AsyncMock(return_value=True), get=AsyncMock(return_value=None)),
        storage=SimpleNamespace(head_bucket=Mock()), settings=Settings(),
    )
    assert (await check_dependencies(resources))["worker"]["status"] == "unavailable"
