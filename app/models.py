from datetime import datetime
from ipaddress import IPv4Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]
DEFAULT_PAGE_SIZE = 20


class _DeviceFields(BaseModel):
    device_id: str
    name: str
    device_type: DeviceType
    ip_address: IPv4Address
    status: DeviceStatus = "online"

    @field_validator("ip_address", mode="before")
    @classmethod
    def validate_ipv4_input(cls, value: object) -> object:
        if not isinstance(value, (str, IPv4Address)):
            raise ValueError("ip_address must be an IPv4 address in dotted decimal notation")
        return value


class DeviceCreate(_DeviceFields):
    device_id: Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "device_id": "RTR-101",
                    "name": "Branch Router",
                    "device_type": "router",
                    "ip_address": "192.168.10.1",
                    "status": "online",
                }
            ]
        }
    )


class DeviceResponse(_DeviceFields):
    pass


class DeviceListQuery(BaseModel):
    status: DeviceStatus | None = None
    device_type: DeviceType | None = None
    search: str | None = Field(default=None, description="Case-insensitive name or IP substring")
    limit: int | None = Field(default=None, ge=1, le=100)
    offset: int | None = Field(default=None, ge=0)

    @property
    def effective_limit(self) -> int | None:
        if self.limit is None and self.offset is not None:
            return DEFAULT_PAGE_SIZE
        return self.limit


class DeviceSummaryResponse(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class DeviceProbeResponse(BaseModel):
    device_id: str
    reachable: bool
    simulated: bool


class StatusUpdate(BaseModel):
    status: DeviceStatus

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "offline"}]})


class AlertResponse(BaseModel):
    device_id: str
    message: str
    timestamp: datetime


class DeviceTypeCounts(BaseModel):
    device_type: DeviceType
    total_count: int
    online_count: int
    offline_count: int


class DeviceAlertCount(BaseModel):
    device_id: str
    device_name: str
    alert_count: int


class LatestDeviceAlert(AlertResponse):
    id: int
    device_name: str | None


class DeviceAnalyticsResponse(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_counts_by_type: list[DeviceTypeCounts]
    total_alerts: int
    alert_counts_by_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestDeviceAlert]
