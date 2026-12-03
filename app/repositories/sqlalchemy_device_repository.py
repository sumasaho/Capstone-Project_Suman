from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timezone

from sqlalchemy import literal_column, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceResponse, DeviceStatus


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @contextmanager
    def atomic(self) -> Iterator[None]:
        # Take SQLite's write lock before checking a device or its current status.
        # Keep the transaction open through the request dependency's commit or rollback.
        connection = self._session.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        yield

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        self._session.add(DeviceRow(**device.model_dump(mode="json")))
        return device.model_copy()

    def list_devices(self) -> list[DeviceResponse]:
        # Retain registration order from the in-memory repository.
        statement = select(DeviceRow).order_by(literal_column("devices.rowid"))
        rows = self._session.scalars(statement)
        return [DeviceResponse.model_validate(row, from_attributes=True) for row in rows]

    def _find_device_row(self, device_id: str) -> DeviceRow | None:
        return self._session.scalar(select(DeviceRow).where(DeviceRow.device_id == device_id))

    def get_device(self, device_id: str) -> DeviceResponse | None:
        row = self._find_device_row(device_id)
        if row is None:
            return None
        return DeviceResponse.model_validate(row, from_attributes=True)

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self._find_device_row(device_id)
        if row is None:
            return None
        row.status = status
        return DeviceResponse.model_validate(row, from_attributes=True)

    def save_alert(self, alert: AlertResponse) -> None:
        # Store UTC as a naive timestamp because SQLite drops timezone offsets.
        timestamp = alert.timestamp
        if timestamp.tzinfo is not None:
            timestamp = timestamp.astimezone(timezone.utc).replace(tzinfo=None)
        self._session.add(
            AlertRow(device_id=alert.device_id, message=alert.message, timestamp=timestamp)
        )

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id))
        return [
            AlertResponse(
                device_id=row.device_id,
                message=row.message,
                timestamp=row.timestamp.replace(tzinfo=timezone.utc),
            )
            for row in rows
        ]
