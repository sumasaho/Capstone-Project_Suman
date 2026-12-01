from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from threading import RLock
from typing import Protocol

from app.models import AlertResponse, DeviceResponse, DeviceStatus


class DeviceRepository(Protocol):
    """Storage operations used by the device service and offline event."""

    def atomic(self) -> AbstractContextManager[None]: ...
    def add_device(self, device: DeviceResponse) -> DeviceResponse: ...
    def list_devices(self) -> list[DeviceResponse]: ...
    def get_device(self, device_id: str) -> DeviceResponse | None: ...
    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None: ...
    def save_alert(self, alert: AlertResponse) -> None: ...
    def list_alerts(self) -> list[AlertResponse]: ...


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self._devices: dict[str, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []
        self._lock = RLock()

    @contextmanager
    def atomic(self) -> Iterator[None]:
        """Protect a sequence of reads and writes from overlapping requests."""
        with self._lock:
            yield

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        with self._lock:
            self._devices[device.device_id] = device.model_copy()
            return device.model_copy()

    def list_devices(self) -> list[DeviceResponse]:
        with self._lock:
            return [device.model_copy() for device in self._devices.values()]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        with self._lock:
            device = self._devices.get(device_id)
            return device.model_copy() if device is not None else None

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None:
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                return None

            updated = device.model_copy(update={"status": status})
            self._devices[device_id] = updated
            return updated.model_copy()

    def save_alert(self, alert: AlertResponse) -> None:
        with self._lock:
            self._alerts.append(alert.model_copy())

    def list_alerts(self) -> list[AlertResponse]:
        with self._lock:
            return [alert.model_copy() for alert in self._alerts]
