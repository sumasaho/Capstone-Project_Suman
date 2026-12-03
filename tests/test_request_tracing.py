import json
import re
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.logging_config import configure_logging
from app.main import app, get_device_service


@pytest.fixture
def client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, authenticate_test_admin: Callable[[TestClient], None]
) -> Iterator[TestClient]:
    database_path = tmp_path / "request-tracing.db"
    engine = database.create_sqlite_engine(f"sqlite:///{database_path.as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))

    def override_get_session() -> Iterator[Session]:
        yield from database.get_session()

    monkeypatch.setitem(app.dependency_overrides, database.get_session, override_get_session)
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            authenticate_test_admin(test_client)
            yield test_client
    finally:
        engine.dispose()


@pytest.fixture
def device_payload() -> dict[str, str]:
    return {
        "device_id": "RTR-401",
        "name": "Demo registration body marker",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }


def read_logs(capsys: pytest.CaptureFixture[str]) -> tuple[str, list[dict[str, Any]]]:
    captured = capsys.readouterr()
    output = captured.out + captured.err
    return output, [json.loads(line) for line in output.splitlines() if line.strip()]


def test_request_ids_are_validated_and_isolated(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    supplied = "lab_trace-401"
    invalid = "untrusted/header-value"
    oversized = "x" * 65

    with structlog.contextvars.bound_contextvars(stale_marker="DEMO-STALE-CONTEXT"):
        responses = [
            client.get("/health", headers={"X-Request-ID": supplied}),
            client.get("/health", params={"token": "DEMO-QUERY-MARKER"}),
            client.get("/health", headers={"X-Request-ID": invalid}),
            client.get("/health", headers={"X-Request-ID": oversized}),
        ]
    assert all(response.status_code == 200 for response in responses)
    request_ids = [response.headers["X-Request-ID"] for response in responses]
    assert request_ids[0] == supplied
    assert all(re.fullmatch(r"[0-9a-f]{32}", request_id) for request_id in request_ids[1:])
    assert len(set(request_ids)) == len(responses)

    output, logs = read_logs(capsys)
    assert invalid not in output
    assert oversized not in output
    assert "DEMO-QUERY-MARKER" not in output
    assert "DEMO-STALE-CONTEXT" not in output
    completed = [entry for entry in logs if entry["event"] == "request_completed"]
    assert [entry["request_id"] for entry in completed] == request_ids
    for entry in completed:
        assert entry["level"] == "info"
        assert datetime.fromisoformat(entry["timestamp"]).utcoffset() == timedelta(0)
        assert entry["method"] == "GET"
        assert entry["path"] == "/health"
        assert entry["status_code"] == 200
        assert isinstance(entry["duration_ms"], (int, float))
        assert entry["duration_ms"] >= 0


def test_device_events_share_request_ids_and_offline_alert_is_persisted_once(
    client: TestClient, device_payload: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    registration = client.post(
        "/devices", json=device_payload, headers={"X-Request-ID": "lab-register-401"}
    )
    assert registration.status_code == 201
    assert registration.json() == device_payload

    status_path = "/devices/RTR-401/status"
    update = client.patch(
        status_path, json={"status": "offline"}, headers={"X-Request-ID": "lab-trace-401"}
    )
    assert update.status_code == 200
    assert update.json()["status"] == "offline"
    assert update.headers["X-Request-ID"] == "lab-trace-401"
    first_alerts = client.get("/alerts").json()
    assert len(first_alerts) == 1
    assert first_alerts[0]["device_id"] == "RTR-401"

    repeat = client.patch(
        status_path, json={"status": "offline"}, headers={"X-Request-ID": "lab-repeat-401"}
    )
    assert repeat.status_code == 200
    assert client.get("/alerts").json() == first_alerts

    output, logs = read_logs(capsys)
    assert device_payload["name"] not in output
    assert device_payload["ip_address"] not in output
    registered = [entry for entry in logs if entry.get("request_id") == "lab-register-401"]
    assert [entry["event"] for entry in registered] == [
        "device_registration_requested",
        "device_registered",
        "request_completed",
    ]
    assert all(entry["device_id"] == "RTR-401" for entry in registered[:2])

    changed = [entry for entry in logs if entry.get("request_id") == "lab-trace-401"]
    assert [entry["event"] for entry in changed] == [
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    ]
    assert all(entry["device_id"] == "RTR-401" for entry in changed[:2])
    assert changed[2]["path"] == "/devices/{device_id}/status"
    assert changed[2]["method"] == "PATCH"
    assert changed[2]["status_code"] == 200
    alerts = [entry for entry in logs if entry["event"] == "offline_alert_created"]
    assert len(alerts) == 1


def test_domain_errors_warn_once_and_validation_remains_422(
    client: TestClient, device_payload: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert client.post("/devices", json=device_payload).status_code == 201
    duplicate = client.post(
        "/devices", json=device_payload, headers={"X-Request-ID": "duplicate"}
    )
    missing = client.get("/devices/MISSING-94", headers={"X-Request-ID": "missing"})
    invalid = client.patch(
        "/devices/RTR-401/status",
        json={"status": "DEMO-BAD-STATUS"},
        headers={"X-Request-ID": "invalid-status"},
    )
    unsafe = client.get("/devices/unsafe%20device", headers={"X-Request-ID": "unsafe-id"})
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device 'RTR-401' already exists."}
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Device 'MISSING-94' was not found."}
    assert invalid.status_code == 422
    assert invalid.json()["detail"][0]["loc"] == ["body", "status"]
    assert unsafe.status_code == 404
    assert unsafe.json() == {"detail": "Device 'unsafe device' was not found."}

    output, logs = read_logs(capsys)
    assert "DEMO-BAD-STATUS" not in output
    assert "unsafe device" not in output
    for response, request_id in [
        (duplicate, "duplicate"),
        (missing, "missing"),
        (invalid, "invalid-status"),
        (unsafe, "unsafe-id"),
    ]:
        assert response.headers["X-Request-ID"] == request_id
        completed = [
            entry
            for entry in logs
            if entry["event"] == "request_completed" and entry["request_id"] == request_id
        ]
        assert [entry["status_code"] for entry in completed] == [response.status_code]

    warnings = [entry for entry in logs if entry["level"] == "warning"]
    assert [entry["request_id"] for entry in warnings] == ["duplicate", "missing", "unsafe-id"]
    assert warnings[0]["event"] == "device_already_exists"
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == "RTR-401"
    assert warnings[1]["event"] == "device_not_found"
    assert warnings[1]["error_type"] == "DeviceNotFoundError"
    assert warnings[1]["device_id"] == "MISSING-94"
    assert warnings[2]["device_id"] == "***"


def test_rendered_logs_redact_sensitive_fields_case_insensitively(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    configure_logging()
    sensitive = {
        "token": "DEMO-DO-NOT-USE",
        "Password": "DEMO-PASSWORD",
        "API_KEY": "DEMO-API-KEY",
        "Authorization": "DEMO-AUTHORIZATION",
        "secret": "DEMO-SECRET",
    }
    structlog.get_logger("netpulse.tests").info(
        "redaction_demo", device_id="RTR-TEST", **sensitive
    )

    output, logs = read_logs(capsys)
    assert all(value not in output for value in sensitive.values())
    assert len(logs) == 1
    assert logs[0]["event"] == "redaction_demo"
    assert logs[0]["device_id"] == "RTR-TEST"
    assert {key: logs[0][key] for key in sensitive} == dict.fromkeys(sensitive, "***")


def test_unexpected_error_logs_safe_stack_and_preserves_response_id(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken_service() -> None:
        raise RuntimeError("DEMO-INTERNAL-ERROR")

    monkeypatch.setitem(app.dependency_overrides, get_device_service, broken_service)
    response = client.get("/devices/RTR-401", headers={"X-Request-ID": "lab-error-401"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "lab-error-401"
    assert "DEMO-INTERNAL-ERROR" not in response.text
    output, logs = read_logs(capsys)
    assert "DEMO-INTERNAL-ERROR" not in output
    traced = [entry for entry in logs if entry.get("request_id") == "lab-error-401"]
    assert [entry["event"] for entry in traced] == ["request_failed", "request_completed"]
    assert traced[0]["level"] == "error"
    assert traced[0]["error_type"] == "RuntimeError"
    assert any(frame["function"] == "broken_service" for frame in traced[0]["stack_trace"])
    assert traced[1]["status_code"] == 500
