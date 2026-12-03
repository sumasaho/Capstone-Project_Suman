from datetime import timezone
from typing import get_args

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db.database import begin_sqlite_transaction
from app.db.models import AlertRow, DeviceRow
from app.models import (
    DeviceAlertCount,
    DeviceAnalyticsResponse,
    DeviceType,
    DeviceTypeCounts,
    LatestDeviceAlert,
)

LATEST_ALERT_LIMIT = 5

_DEVICE_GROUPS = (
    select(DeviceRow.device_type, DeviceRow.status, func.count().label("device_count"))
    .where(or_(DeviceRow.status == "online", DeviceRow.status == "offline"))
    .group_by(DeviceRow.device_type, DeviceRow.status)
)

_ALERT_COUNT = func.count(AlertRow.id).label("alert_count")
_DEVICE_ALERT_COUNTS = (
    select(DeviceRow.device_id, DeviceRow.name.label("device_name"), _ALERT_COUNT)
    .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
    .group_by(DeviceRow.device_id, DeviceRow.name)
    .order_by(_ALERT_COUNT.desc(), DeviceRow.device_id)
)
_REPEATED_DEVICE_ALERT_COUNTS = (
    select(DeviceRow.device_id, DeviceRow.name.label("device_name"), _ALERT_COUNT)
    .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
    .group_by(DeviceRow.device_id, DeviceRow.name)
    .having(_ALERT_COUNT > 1)
    .order_by(_ALERT_COUNT.desc(), DeviceRow.device_id)
)

_RANKED_ALERTS = select(
    AlertRow.id.label("alert_id"),
    func.row_number()
    .over(
        partition_by=AlertRow.device_id,
        order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
    )
    .label("position"),
).subquery()

_LATEST_ALERTS = (
    select(AlertRow, DeviceRow.name)
    .join(
        _RANKED_ALERTS,
        and_(AlertRow.id == _RANKED_ALERTS.c.alert_id, _RANKED_ALERTS.c.position == 1),
    )
    .outerjoin(DeviceRow, AlertRow.device_id == DeviceRow.device_id)
    .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
    .limit(LATEST_ALERT_LIMIT)
)


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_device_analytics(self) -> DeviceAnalyticsResponse:
        # Read every section from one SQLite snapshot.
        begin_sqlite_transaction(self._session)
        groups = {
            (device_type, status): count
            for device_type, status, count in self._session.execute(_DEVICE_GROUPS)
        }
        device_counts = []
        for device_type in get_args(DeviceType):
            online = groups.get((device_type, "online"), 0)
            offline = groups.get((device_type, "offline"), 0)
            device_counts.append(
                DeviceTypeCounts(
                    device_type=device_type,
                    online_count=online,
                    offline_count=offline,
                    total_count=online + offline,
                )
            )

        return DeviceAnalyticsResponse(
            total_devices=sum(count.total_count for count in device_counts),
            online_count=sum(count.online_count for count in device_counts),
            offline_count=sum(count.offline_count for count in device_counts),
            device_counts_by_type=device_counts,
            total_alerts=self._session.scalar(select(func.count(AlertRow.id))) or 0,
            alert_counts_by_device=[
                DeviceAlertCount.model_validate(row)
                for row in self._session.execute(_DEVICE_ALERT_COUNTS).mappings()
            ],
            repeated_alert_devices=[
                DeviceAlertCount.model_validate(row)
                for row in self._session.execute(_REPEATED_DEVICE_ALERT_COUNTS).mappings()
            ],
            latest_alerts=[
                LatestDeviceAlert(
                    id=alert.id,
                    device_id=alert.device_id,
                    device_name=device_name,
                    message=alert.message,
                    timestamp=alert.timestamp.replace(tzinfo=timezone.utc),
                )
                for alert, device_name in self._session.execute(_LATEST_ALERTS)
            ],
        )

    def inspect_query_plans(self) -> dict[str, list[str]]:
        connection = self._session.connection()
        queries = {
            "Device counts by type and status": _DEVICE_GROUPS,
            "Alert counts including devices with no alerts": _DEVICE_ALERT_COUNTS,
            "Devices with repeated alerts": _REPEATED_DEVICE_ALERT_COUNTS,
            "Latest alert per device": _LATEST_ALERTS,
        }
        plans = {}
        for label, query in queries.items():
            statement = query.compile(connection, compile_kwargs={"literal_binds": True})
            rows = connection.exec_driver_sql(f"EXPLAIN QUERY PLAN {statement}")
            plans[label] = [row[3] for row in rows]
        return plans
