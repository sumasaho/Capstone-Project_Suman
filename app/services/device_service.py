from __future__ import annotations

import structlog

from app import events
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceListQuery,
    DeviceResponse,
    DeviceSummaryResponse,
    DeviceType,
    StatusUpdate,
)
from app.repositories.contracts import DeviceRepository

logger = structlog.get_logger("netpulse.services.devices")


class _DeviceError(Exception):
    def __init__(self, *args: object, device_id: str | None = None) -> None:
        super().__init__(*args)
        self.device_id = device_id


class DeviceAlreadyExistsError(_DeviceError):
    pass


class DeviceNotFoundError(_DeviceError):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        with self._repository.atomic():
            if self._repository.get_device(device.device_id) is not None:
                raise DeviceAlreadyExistsError(
                    f"Device '{device.device_id}' already exists.", device_id=device.device_id
                )
            registered = self._repository.add_device(DeviceResponse(**device.model_dump()))
        logger.info("device_registered", device_id=safe_device_id(registered.device_id))
        return registered

    def list(self, query: DeviceListQuery | None = None) -> list[DeviceResponse]:
        if query is None:
            return self._repository.list_devices()
        return self._repository.list_devices(query)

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
            raise DeviceNotFoundError(
                f"Device '{device_id}' was not found.", device_id=device_id
            )
        return device

    def update_status(self, device_id: str, update: StatusUpdate) -> DeviceResponse:
        with self._repository.atomic():
            current = self.get_device(device_id)
            updated = self._repository.update_status(device_id, update.status)
            if updated is None:
                raise DeviceNotFoundError(
                    f"Device '{device_id}' was not found.", device_id=device_id
                )
            if current.status != updated.status:
                logger.info(
                    "device_status_changed",
                    device_id=safe_device_id(device_id),
                    previous_status=current.status,
                    new_status=updated.status,
                )
            if current.status == "online" and updated.status == "offline":
                events.create_offline_alert(self._repository, device_id)
                logger.info("offline_alert_created", device_id=safe_device_id(device_id))
            return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()
