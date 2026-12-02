from fastapi import APIRouter, status
from pydantic import BaseModel

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceProbeResponse,
    DeviceResponse,
    DeviceSummaryResponse,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


class ErrorResponse(BaseModel):
    detail: str


def create_device_router(service: DeviceService) -> APIRouter:
    router = APIRouter()
    not_found = {404: {"model": ErrorResponse, "description": "Device not found"}}

    @router.post(
        "/devices",
        response_model=DeviceResponse,
        status_code=status.HTTP_201_CREATED,
        responses={409: {"model": ErrorResponse, "description": "Device ID already exists"}},
        summary="Register a device",
    )
    def register_device(device: DeviceCreate) -> DeviceResponse:
        return service.register(device)

    @router.get("/devices", response_model=list[DeviceResponse], summary="List devices")
    def list_devices() -> list[DeviceResponse]:
        return service.list()

    @router.get(
        "/devices/summary",
        response_model=DeviceSummaryResponse,
        summary="Summarize registered devices",
    )
    def get_device_summary() -> DeviceSummaryResponse:
        return service.get_device_summary()

    @router.get(
        "/devices/{device_id}",
        response_model=DeviceResponse,
        responses=not_found,
        summary="Get a device",
    )
    def get_device(device_id: str) -> DeviceResponse:
        return service.get_device(device_id)

    @router.patch(
        "/devices/{device_id}/status",
        response_model=DeviceResponse,
        responses=not_found,
        summary="Update device status",
    )
    def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
        return service.update_status(device_id, update)

    @router.get(
        "/devices/{device_id}/probe",
        response_model=DeviceProbeResponse,
        responses=not_found,
        summary="Simulate a device probe",
    )
    async def probe_device(device_id: str) -> dict[str, str | bool]:
        service.get_device(device_id)
        return await simulate_device_probe(device_id)

    @router.get("/alerts", response_model=list[AlertResponse], summary="List offline alerts")
    def list_alerts() -> list[AlertResponse]:
        return service.list_alerts()

    return router
