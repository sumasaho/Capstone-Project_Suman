from typing import Literal

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import create_device_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="NetPulse", description="Device inventory and offline alerts.")
app.include_router(create_device_router(DeviceService(InMemoryDeviceRepository())))


@app.exception_handler(DeviceAlreadyExistsError)
async def handle_device_already_exists(
    _request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(DeviceNotFoundError)
async def handle_device_not_found(
    _request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.get("/health", response_model=HealthResponse, summary="Check API health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
