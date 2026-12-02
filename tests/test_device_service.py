from datetime import timedelta

import pytest

from app.models import DeviceCreate, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


@pytest.fixture
def device() -> DeviceCreate:
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_register_stores_device(service: DeviceService, device: DeviceCreate) -> None:
    registered = service.register(device)

    assert registered.device_id == device.device_id
    assert registered.name == device.name
    assert registered.device_type == device.device_type
    assert registered.ip_address == device.ip_address
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_duplicate_device_id_is_rejected(
    service: DeviceService, device: DeviceCreate
) -> None:
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)

    assert len(service.list()) == 1


def test_missing_device_id_is_rejected(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get("MISSING")

    with pytest.raises(DeviceNotFoundError):
        service.update_status("MISSING", StatusUpdate(status="offline"))


def test_initial_offline_registration_creates_no_alert(
    service: DeviceService, device: DeviceCreate
) -> None:
    offline_device = DeviceCreate(
        **device.model_dump(exclude={"status"}), status="offline"
    )

    assert service.register(offline_device).status == "offline"
    assert service.list_alerts() == []


def test_online_to_offline_creates_one_alert(
    service: DeviceService, device: DeviceCreate
) -> None:
    service.register(device)

    updated = service.update_status(device.device_id, StatusUpdate(status="offline"))

    assert updated.status == "offline"
    assert service.get(device.device_id).status == "offline"
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert "offline" in alerts[0].message.lower()
    assert alerts[0].timestamp.utcoffset() == timedelta(0)


def test_repeated_offline_update_creates_no_extra_alert(
    service: DeviceService, device: DeviceCreate
) -> None:
    service.register(device)
    offline = StatusUpdate(status="offline")

    service.update_status(device.device_id, offline)
    first_alerts = service.list_alerts()
    service.update_status(device.device_id, offline)

    assert len(first_alerts) == 1
    assert service.list_alerts() == first_alerts


def test_empty_device_summary(service: DeviceService) -> None:
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_device_summary_counts_statuses_and_sorts_unique_types(
    service: DeviceService, device: DeviceCreate
) -> None:
    service.register(
        DeviceCreate(
            device_id="SW-102",
            name="Floor Switch",
            device_type="switch",
            ip_address="192.168.10.2",
        )
    )
    service.register(device)
    service.register(
        DeviceCreate(
            device_id="RTR-103",
            name="Backup Router",
            device_type="router",
            ip_address="192.168.10.3",
        )
    )
    service.update_status(device.device_id, StatusUpdate(status="offline"))

    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }
