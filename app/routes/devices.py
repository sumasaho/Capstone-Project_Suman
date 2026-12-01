from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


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
        try:
            return service.register(device)
        except DeviceAlreadyExistsError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @router.get("/devices", response_model=list[DeviceResponse], summary="List devices")
    def list_devices() -> list[DeviceResponse]:
        return service.list()

    @router.get(
        "/devices/{device_id}",
        response_model=DeviceResponse,
        responses=not_found,
        summary="Get a device",
    )
    def get_device(device_id: str) -> DeviceResponse:
        try:
            return service.get(device_id)
        except DeviceNotFoundError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @router.patch(
        "/devices/{device_id}/status",
        response_model=DeviceResponse,
        responses=not_found,
        summary="Update device status",
    )
    def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
        try:
            return service.update_status(device_id, update)
        except DeviceNotFoundError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @router.get("/alerts", response_model=list[AlertResponse], summary="List offline alerts")
    def list_alerts() -> list[AlertResponse]:
        return service.list_alerts()

    return router
