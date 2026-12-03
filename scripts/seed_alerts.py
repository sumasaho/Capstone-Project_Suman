import sqlite3
import sys
from argparse import ArgumentParser
from collections.abc import Callable
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from itertools import cycle
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session

from app.db import database
from app.db.models import AlertRow, DeviceRow

DEMO_ALERT_MESSAGES = (
    "[DEMO NetPulse Hands-on 7] First connectivity interruption",
    "[DEMO NetPulse Hands-on 7] Repeated connectivity interruption",
    "[DEMO NetPulse Hands-on 7] Device unreachable during a check",
    "[DEMO NetPulse Hands-on 7] Device missed a health check",
)
PREFERRED_DEVICE_IDS = ("RTR-DEMO-01", "SW-DEMO-01", "SRV-DEMO-01")


def backup_database(path: Path) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = path.with_name(f"{path.name}-hands-on-7-{timestamp}.backup")
    source_uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source_uri, uri=True)) as source:
        with closing(sqlite3.connect(backup)) as target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise RuntimeError("SQLite backup failed its integrity check.")
    return backup


def seed_alerts(session: Session, before_write: Callable[[], None]) -> tuple[list[int], int]:
    database.begin_sqlite_transaction(session, immediate=True)
    device_ids = session.scalars(select(DeviceRow.device_id).order_by(DeviceRow.device_id)).all()
    if not device_ids:
        raise ValueError("Register at least one device before seeding demo alerts.")

    existing = set(
        session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_ALERT_MESSAGES)))
    )
    preferred = [device_id for device_id in PREFERRED_DEVICE_IDS if device_id in device_ids]
    remaining = [device_id for device_id in device_ids if device_id not in preferred]
    targets = cycle(preferred + remaining)
    repeated_device = next(targets)
    device_targets = (repeated_device, repeated_device, next(targets), next(targets))
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    rows = [
        AlertRow(
            device_id=device_id,
            message=message,
            timestamp=now - timedelta(minutes=len(DEMO_ALERT_MESSAGES) - index - 1),
        )
        for index, (device_id, message) in enumerate(zip(device_targets, DEMO_ALERT_MESSAGES))
        if message not in existing
    ]
    if rows:
        before_write()
        session.add_all(rows)
        session.flush()
    return [row.id for row in rows], len(existing)


def cleanup_demo_alerts(session: Session, before_write: Callable[[], None]) -> list[int]:
    database.begin_sqlite_transaction(session, immediate=True)
    ids = list(
        session.scalars(
            select(AlertRow.id)
            .where(AlertRow.message.in_(DEMO_ALERT_MESSAGES))
            .order_by(AlertRow.id)
        )
    )
    if ids:
        before_write()
        session.execute(delete(AlertRow).where(AlertRow.id.in_(ids)))
    return ids


def main() -> None:
    parser = ArgumentParser(description="Seed or remove only the Hands-on 7 demo alerts.")
    parser.add_argument(
        "--cleanup", action="store_true", help="remove the exact demo alert records"
    )
    args = parser.parse_args()

    database_file = Path(database.engine.url.database or "netpulse.db")
    if not database_file.is_file() or not inspect(database.engine).has_table("alerts"):
        parser.error("The current SQLite database does not have an alerts table.")

    def save_backup() -> None:
        print(f"Backup: {backup_database(database_file)}")

    try:
        with contextmanager(database.get_session)() as session:
            if args.cleanup:
                ids = cleanup_demo_alerts(session, save_backup)
            else:
                ids, skipped = seed_alerts(session, save_backup)
    except ValueError as error:
        parser.error(str(error))

    if args.cleanup:
        print(f"Demo alert cleanup: removed={len(ids)}, ids={ids}")
    else:
        print(f"Demo alert seed: inserted={len(ids)}, skipped={skipped}, ids={ids}")


if __name__ == "__main__":
    main()
