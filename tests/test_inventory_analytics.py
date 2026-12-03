import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.db.models import AlertRow, DeviceRow
from app.main import app
from app.models import DEFAULT_PAGE_SIZE
from scripts.seed_alerts import backup_database, cleanup_demo_alerts, seed_alerts
from scripts.seed_devices import DEMO_DEVICES, seed_devices


@pytest.fixture
def client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, authenticate_test_admin: Callable[[TestClient], None]
) -> Iterator[TestClient]:
    engine = database.create_sqlite_engine(f"sqlite:///{tmp_path / 'inventory.db'}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    with TestClient(app) as test_client:
        authenticate_test_admin(test_client)
        yield test_client


def test_seed_devices_preserves_original_records_and_matches_exact_dataset(
    client: TestClient,
) -> None:
    original = {
        "device_id": "RTR-DEMO-01",
        "name": "Existing learner device",
        "device_type": "router",
        "ip_address": "192.0.2.25",
    }
    assert client.post("/devices", json=original).status_code == 201

    with database.SessionLocal.begin() as session:
        assert seed_devices(session) == (15, 0)
    with database.SessionLocal.begin() as session:
        assert seed_devices(session) == (0, 15)

    devices = client.get("/devices").json()
    assert len(devices) == 16
    assert devices[0] == {**original, "status": "online"}
    inserted = {
        (row["name"], row["device_type"], row["ip_address"], row["status"]) for row in devices[1:]
    }
    assert inserted == {demo[1:] for demo in DEMO_DEVICES}
    assert client.get("/alerts").json() == []


def test_inventory_filters_and_pagination_use_one_sorted_result(client: TestClient) -> None:
    with database.SessionLocal.begin() as session:
        seed_devices(session)
        session.add_all(
            DeviceRow(
                device_id=f"ORIGINAL-{index:02d}",
                name=f"Learner device {index}",
                device_type="server",
                ip_address=f"192.0.2.{index + 1}",
                status="online",
            )
            for index in reversed(range(8))
        )

    devices = client.get("/devices").json()
    device_ids = [device["device_id"] for device in devices]
    assert device_ids == sorted(device_ids)
    assert len(devices) == DEFAULT_PAGE_SIZE + 3
    assert client.get("/devices", params={"offset": 1}).json() == devices[1 : DEFAULT_PAGE_SIZE + 1]
    assert client.get("/devices", params={"limit": 5, "offset": 5}).json() == devices[5:10]
    assert client.get("/devices", params={"offset": 100}).json() == []

    offline = client.get("/devices", params={"status": "offline"}).json()
    assert len(offline) == 4
    assert all(row["status"] == "offline" for row in offline)
    routers = client.get("/devices", params={"device_type": "router"}).json()
    assert len(routers) == 5
    assert all(row["device_type"] == "router" for row in routers)
    response = client.get(
        "/devices",
        params={"status": "online", "device_type": "router", "search": "cISCo"},
        headers={"X-Request-ID": "inventory-check"},
    )
    assert response.headers["X-Request-ID"] == "inventory-check"
    assert [row["device_id"] for row in response.json()] == ["RTR-DEMO-01"]
    assert [row["device_id"] for row in client.get("/devices?search=192.168.60.11").json()] == [
        "RTR-DEMO-01"
    ]
    assert client.get("/devices", params={"search": "%"}).json() == []


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "status=unknown"])
def test_inventory_rejects_invalid_query_parameters(client: TestClient, query: str) -> None:
    assert client.get(f"/devices?{query}").status_code == 422


def test_registration_validates_inputs_and_persists_the_new_api_record(client: TestClient) -> None:
    valid = {
        "device_id": "RTR-106",
        "name": " Chennai-Edge-Router  ",
        "device_type": "router",
        "ip_address": "192.168.80.10",
    }
    for bad_fields in (
        {"name": "   "},
        {"name": "a" * 101},
        {"device_type": "invalid"},
        {"ip_address": "192.168.999.10"},
    ):
        assert client.post("/devices", json={**valid, **bad_fields}).status_code == 422

    registration = client.post("/devices", json=valid)
    assert registration.status_code == 201
    assert registration.json() == {**valid, "name": "Chennai-Edge-Router", "status": "online"}
    response = client.get("/devices?search=Chennai&status=online&device_type=router")
    assert response.json() == [registration.json()]
    duplicate = client.post("/devices", json=valid)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device 'RTR-106' already exists."}


def test_analytics_returns_zero_counts_and_empty_alert_lists(client: TestClient) -> None:
    response = client.get("/analytics/devices", headers={"X-Request-ID": "empty-analytics"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "empty-analytics"
    assert response.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_counts_by_type": [
            {"device_type": kind, "total_count": 0, "online_count": 0, "offline_count": 0}
            for kind in ("router", "switch", "server")
        ],
        "total_alerts": 0,
        "alert_counts_by_device": [],
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_analytics_groups_device_statuses_joins_counts_and_resolves_latest_ties(
    client: TestClient,
) -> None:
    with database.SessionLocal.begin() as session:
        seed_devices(session)
        then = datetime(2025, 5, 11, 12)
        tied = then + timedelta(hours=1)
        session.add_all(
            [
                AlertRow(device_id="RTR-DEMO-01", message="Older", timestamp=then),
                AlertRow(device_id="RTR-DEMO-01", message="Earlier tie", timestamp=tied),
                AlertRow(device_id="RTR-DEMO-01", message="Latest router alert", timestamp=tied),
                AlertRow(
                    device_id="SRV-DEMO-01",
                    message="Latest server alert",
                    timestamp=then + timedelta(hours=2),
                ),
                AlertRow(
                    device_id="DECOMMISSIONED",
                    message="Historical alert",
                    timestamp=then + timedelta(hours=3),
                ),
            ]
        )

    result = client.get("/analytics/devices").json()
    assert (result["total_devices"], result["online_count"], result["offline_count"]) == (15, 11, 4)
    distributions = [
        (row["online_count"], row["offline_count"]) for row in result["device_counts_by_type"]
    ]
    assert distributions == [(3, 2), (4, 1), (4, 1)]
    assert result["total_alerts"] == 5
    assert len(result["alert_counts_by_device"]) == 15
    counts = {row["device_id"]: row["alert_count"] for row in result["alert_counts_by_device"]}
    assert (counts["RTR-DEMO-01"], counts["SRV-DEMO-01"], counts["SW-DEMO-01"]) == (3, 1, 0)
    assert result["repeated_alert_devices"] == [
        {"device_id": "RTR-DEMO-01", "device_name": "Cisco-Core-Router-01", "alert_count": 3}
    ]
    latest = result["latest_alerts"]
    assert [row["message"] for row in latest] == [
        "Historical alert", "Latest server alert", "Latest router alert"
    ]
    assert latest[0]["device_name"] is None
    assert latest[2]["device_name"] == "Cisco-Core-Router-01"
    assert all(row["timestamp"].endswith("Z") for row in latest)


def test_alert_seed_backs_up_then_inserts_once_and_can_remove_only_its_rows(
    client: TestClient, tmp_path: Path
) -> None:
    learner_message = "[DEMO NetPulse Hands-on 7] Existing learner note"
    backups = []

    def save_backup() -> None:
        backups.append(backup_database(tmp_path / "inventory.db"))

    with database.SessionLocal.begin() as session:
        seed_devices(session)
        session.add(
            AlertRow(device_id="RTR-DEMO-01", message=learner_message, timestamp=datetime(2025, 3, 1))
        )

    before = client.get("/devices").json()
    with database.SessionLocal.begin() as session:
        ids, skipped = seed_alerts(session, save_backup)
    assert len(ids) == 4 and skipped == 0
    with closing(sqlite3.connect(backups[0])) as backup:
        assert backup.execute("SELECT message FROM alerts").fetchall() == [(learner_message,)]
    with database.SessionLocal.begin() as session:
        assert seed_alerts(session, save_backup) == ([], 4)
    assert len(backups) == 1

    with database.SessionLocal.begin() as session:
        assert cleanup_demo_alerts(session, save_backup) == ids
    with database.SessionLocal.begin() as session:
        assert cleanup_demo_alerts(session, save_backup) == []
        assert list(session.scalars(select(AlertRow.message))) == [learner_message]
    assert len(backups) == 2
    assert client.get("/devices").json() == before
