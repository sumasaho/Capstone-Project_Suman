from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timezone

from sqlalchemy import literal_column, or_, select
from sqlalchemy.orm import Session

from app.db.database import begin_sqlite_transaction
from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceListQuery, DeviceResponse, DeviceStatus


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @contextmanager
    def atomic(self) -> Iterator[None]:
        # Take SQLite's write lock before checking a device or its current status.
        # Keep the transaction open through the request dependency's commit or rollback.
        begin_sqlite_transaction(self._session, immediate=True)
        yield

    def add_device(self, device: DeviceResponse) -> DeviceResponse:
        self._session.add(DeviceRow(**device.model_dump(mode="json")))
        return device.model_copy()

    def list_devices(self, query: DeviceListQuery | None = None) -> list[DeviceResponse]:
        statement = select(DeviceRow)
        if query is None:
            # Internal callers retain the original registration order.
            statement = statement.order_by(literal_column("devices.rowid"))
        else:
            if query.status is not None:
                statement = statement.where(DeviceRow.status == query.status)
            if query.device_type is not None:
                statement = statement.where(DeviceRow.device_type == query.device_type)
            if query.search:
                statement = statement.where(
                    or_(
                        DeviceRow.name.icontains(query.search, autoescape=True),
                        DeviceRow.ip_address.contains(query.search, autoescape=True),
                    )
                )
            statement = statement.order_by(DeviceRow.device_id)
            statement = statement.limit(query.effective_limit).offset(query.offset)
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
