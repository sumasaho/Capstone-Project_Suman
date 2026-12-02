from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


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
