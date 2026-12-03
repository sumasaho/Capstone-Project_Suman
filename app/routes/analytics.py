from fastapi import APIRouter

from app.db.database import RequestSession
from app.models import DeviceAnalyticsResponse
from app.repositories.analytics_repository import AnalyticsRepository

router = APIRouter()


@router.get(
    "/analytics/devices",
    response_model=DeviceAnalyticsResponse,
    summary="Get device and alert analytics",
)
def get_device_analytics(session: RequestSession) -> DeviceAnalyticsResponse:
    return AnalyticsRepository(session).get_device_analytics()
