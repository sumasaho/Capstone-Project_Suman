from collections.abc import Callable
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.auth import require_admin
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceListQuery,
    DeviceProbeResponse,
    DeviceResponse,
    DeviceSummaryResponse,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

logger = structlog.get_logger("netpulse.routes.devices")


class ErrorResponse(BaseModel):
    detail: str


def create_device_router(get_service: Callable[..., DeviceService]) -> APIRouter:
    router = APIRouter()
    service_dependency = Depends(get_service)
    not_found = {404: {"model": ErrorResponse, "description": "Device not found"}}
    forbidden = {403: {"model": ErrorResponse, "description": "Administrator access is required"}}

    @router.post(
        "/devices",
        response_model=DeviceResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_admin)],
        responses={**forbidden, 409: {"model": ErrorResponse, "description": "Device ID already exists"}},
        summary="Register a device",
    )
    def register_device(
        device: DeviceCreate, service: Annotated[DeviceService, service_dependency]
    ) -> DeviceResponse:
        logger.info("device_registration_requested", device_id=safe_device_id(device.device_id))
        return service.register(device)

    @router.get("/devices", response_model=list[DeviceResponse], summary="List devices")
    def list_devices(
        service: Annotated[DeviceService, service_dependency],
        query: Annotated[DeviceListQuery, Query()],
    ) -> list[DeviceResponse]:
        return service.list(query)

    @router.get(
        "/devices/summary",
        response_model=DeviceSummaryResponse,
        summary="Summarize registered devices",
    )
    def get_device_summary(
        service: Annotated[DeviceService, service_dependency]
    ) -> DeviceSummaryResponse:
        return service.get_device_summary()

    @router.get(
        "/devices/{device_id}",
        response_model=DeviceResponse,
        responses=not_found,
        summary="Get a device",
    )
    def get_device(
        device_id: str, service: Annotated[DeviceService, service_dependency]
    ) -> DeviceResponse:
        return service.get_device(device_id)

    @router.patch(
        "/devices/{device_id}/status",
        response_model=DeviceResponse,
        dependencies=[Depends(require_admin)],
        responses={**not_found, **forbidden},
        summary="Update device status",
    )
    def update_device_status(
        device_id: str,
        update: StatusUpdate,
        service: Annotated[DeviceService, service_dependency],
    ) -> DeviceResponse:
        return service.update_status(device_id, update)

    def find_probe_device_id(
        device_id: str, service: Annotated[DeviceService, service_dependency]
    ) -> str:
        return service.get_device(device_id).device_id

    @router.get(
        "/devices/{device_id}/probe",
        response_model=DeviceProbeResponse,
        responses=not_found,
        summary="Simulate a device probe",
    )
    async def probe_device(
        existing_device_id: Annotated[str, Depends(find_probe_device_id)]
    ) -> dict[str, str | bool]:
        return await simulate_device_probe(existing_device_id)

    @router.get("/alerts", response_model=list[AlertResponse], summary="List offline alerts")
    def list_alerts(service: Annotated[DeviceService, service_dependency]) -> list[AlertResponse]:
        return service.list_alerts()

    return router
