from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager
from datetime import timedelta
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate, StatusUpdate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

SessionScope = Callable[[], AbstractContextManager[Session]]


@pytest.fixture
def sqlite_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[SessionScope]:
    database_path = tmp_path / "netpulse-test.db"
    engine = database.create_sqlite_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        database.Base.metadata.create_all(bind=engine)
        monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
        yield contextmanager(database.get_session)
    finally:
        engine.dispose()


@pytest.fixture
def router() -> DeviceCreate:
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_sqlite_persists_devices_and_summary_across_sessions(
    sqlite_session: SessionScope, router: DeviceCreate
) -> None:
    switch = DeviceCreate(
        device_id="SW-102",
        name="Floor Switch",
        device_type="switch",
        ip_address="192.168.10.2",
    )
    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        registered_switch = service.register(switch)
        registered = service.register(router)

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device(router.device_id) == registered
        assert service.list() == [registered_switch, registered]
        updated = service.update_status(router.device_id, StatusUpdate(status="offline"))
        assert updated.status == "offline"

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device(router.device_id) == updated
        assert service.get_device_summary().model_dump() == {
            "total_devices": 2,
            "online_count": 1,
            "offline_count": 1,
            "device_types": ["router", "switch"],
        }


def test_sqlite_duplicate_device_preserves_original(
    sqlite_session: SessionScope, router: DeviceCreate
) -> None:
    with sqlite_session() as session:
        registered = DeviceService(SQLAlchemyDeviceRepository(session)).register(router)

    duplicate = router.model_copy(update={"name": "Duplicate Router"})
    with pytest.raises(DeviceAlreadyExistsError, match="Device 'RTR-101' already exists"):
        with sqlite_session() as session:
            DeviceService(SQLAlchemyDeviceRepository(session)).register(duplicate)

    with sqlite_session() as session:
        assert DeviceService(SQLAlchemyDeviceRepository(session)).list() == [registered]


def test_sqlite_missing_device_raises_domain_errors(sqlite_session: SessionScope) -> None:
    with pytest.raises(DeviceNotFoundError, match="Device 'MISSING' was not found"):
        with sqlite_session() as session:
            DeviceService(SQLAlchemyDeviceRepository(session)).get_device("MISSING")

    with pytest.raises(DeviceNotFoundError, match="Device 'MISSING' was not found"):
        with sqlite_session() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            service.update_status("MISSING", StatusUpdate(status="offline"))


def test_sqlite_repeated_offline_update_leaves_one_persisted_alert(
    sqlite_session: SessionScope, router: DeviceCreate
) -> None:
    with sqlite_session() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(router)

    offline = StatusUpdate(status="offline")
    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.update_status(router.device_id, offline)

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        first_alerts = service.list_alerts()
        assert len(first_alerts) == 1
        assert first_alerts[0].device_id == router.device_id
        assert first_alerts[0].message == f"Device {router.device_id} went offline."
        assert first_alerts[0].timestamp.utcoffset() == timedelta(0)
        service.update_status(router.device_id, offline)

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device(router.device_id).status == "offline"
        assert service.list_alerts() == first_alerts


def test_sqlite_rolls_back_status_and_alert_together(
    sqlite_session: SessionScope, router: DeviceCreate
) -> None:
    with sqlite_session() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(router)

    with pytest.raises(RuntimeError, match="injected before commit"):
        with sqlite_session() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            service.update_status(router.device_id, StatusUpdate(status="offline"))
            session.flush()
            assert session.scalar(select(DeviceRow.status)) == "offline"
            assert session.scalars(select(AlertRow.device_id)).all() == [router.device_id]
            raise RuntimeError("injected before commit")

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device(router.device_id).status == "online"
        assert service.list_alerts() == []


def test_sqlite_concurrent_offline_updates_create_one_alert(
    sqlite_session: SessionScope, router: DeviceCreate
) -> None:
    with sqlite_session() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(router)

    start = Barrier(2, timeout=5)

    def update_offline() -> None:
        with sqlite_session() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            start.wait()
            updated = service.update_status(router.device_id, StatusUpdate(status="offline"))
            assert updated.status == "offline"

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(update_offline)
        second = pool.submit(update_offline)
        first.result(timeout=10)
        second.result(timeout=10)

    with sqlite_session() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device(router.device_id).status == "offline"
        assert [alert.device_id for alert in service.list_alerts()] == [router.device_id]
