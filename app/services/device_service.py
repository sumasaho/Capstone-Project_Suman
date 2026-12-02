from __future__ import annotations

from app import events
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummaryResponse,
    DeviceType,
    StatusUpdate,
)
from app.repositories.contracts import DeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        with self._repository.atomic():
            if self._repository.get_device(device.device_id) is not None:
                raise DeviceAlreadyExistsError(
                    f"Device '{device.device_id}' already exists."
                )
            return self._repository.add_device(DeviceResponse(**device.model_dump()))

    def list(self) -> list[DeviceResponse]:
        return self._repository.list_devices()

    def get_device_summary(self) -> DeviceSummaryResponse:
        devices = self._repository.list_devices()
        status_counts = {"online": 0, "offline": 0}
        device_types: set[DeviceType] = set()
        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type)

        return DeviceSummaryResponse(
            total_devices=len(devices),
            online_count=status_counts["online"],
            offline_count=status_counts["offline"],
            device_types=sorted(device_types),
        )

    def get(self, device_id: str) -> DeviceResponse:
        return self.get_device(device_id)

    def get_device(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
        return device

    def update_status(self, device_id: str, update: StatusUpdate) -> DeviceResponse:
        with self._repository.atomic():
            current = self.get_device(device_id)
            updated = self._repository.update_status(device_id, update.status)
            if updated is None:
                raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
            if current.status == "online" and updated.status == "offline":
                events.create_offline_alert(self._repository, device_id)
            return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()
