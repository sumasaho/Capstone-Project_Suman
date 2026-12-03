from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import structlog
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.types import ASGIApp

from app.db.database import RequestSession, database_lifespan
from app.logging_config import configure_logging, safe_device_id
from app.middleware.request_id import RequestTracingMiddleware
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.routes.analytics import router as analytics_router
from app.routes.devices import create_device_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

logger = structlog.get_logger("netpulse.errors")


class TracedFastAPI(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        # Include FastAPI's default server error responses in HTTP tracing.
        return RequestTracingMiddleware(super().build_middleware_stack())


class HealthResponse(BaseModel):
    status: Literal["ok"]


def get_device_service(session: RequestSession) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with database_lifespan(app):
        yield


app = TracedFastAPI(
    title="NetPulse",
    description="Device inventory and offline alerts.",
    lifespan=lifespan,
)
app.include_router(create_device_router(get_device_service))
app.include_router(analytics_router)


@app.exception_handler(DeviceAlreadyExistsError)
async def handle_device_already_exists(
    _request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "device_already_exists",
        error_type=type(exc).__name__,
        device_id=safe_device_id(exc.device_id),
    )
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(DeviceNotFoundError)
async def handle_device_not_found(
    _request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "device_not_found",
        error_type=type(exc).__name__,
        device_id=safe_device_id(exc.device_id),
    )
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.get("/health", response_model=HealthResponse, summary="Check API health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
