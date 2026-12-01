from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import create_device_router
from app.services.device_service import DeviceService


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="NetPulse", description="Device inventory and offline alerts.")
app.include_router(create_device_router(DeviceService(InMemoryDeviceRepository())))


@app.get("/health", response_model=HealthResponse, summary="Check API health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
