from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock

from app.models import AlertResponse, DeviceListQuery, DeviceResponse, DeviceStatus
from app.repositories.contracts import DeviceRepository as DeviceRepository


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

    def list_devices(self, query: DeviceListQuery | None = None) -> list[DeviceResponse]:
        with self._lock:
            devices = [device.model_copy() for device in self._devices.values()]
        if query is None:
            return devices

        search = (query.search or "").lower()
        devices = [
            device
            for device in devices
            if (query.status is None or device.status == query.status)
            and (query.device_type is None or device.device_type == query.device_type)
            and (search in device.name.lower() or search in str(device.ip_address))
        ]
        devices.sort(key=lambda device: device.device_id)
        start = query.offset or 0
        limit = query.effective_limit
        return devices[start:] if limit is None else devices[start : start + limit]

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
