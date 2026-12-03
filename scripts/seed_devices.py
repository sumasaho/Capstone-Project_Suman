import sys
from contextlib import contextmanager
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import database
from app.db.models import DeviceRow
from app.models import DeviceResponse, DeviceStatus, DeviceType
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository

DEMO_DEVICES: tuple[tuple[str, str, DeviceType, str, DeviceStatus], ...] = (
    ("RTR-DEMO-01", "Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
    ("RTR-DEMO-02", "Branch-Router-02", "router", "192.168.60.12", "offline"),
    ("RTR-DEMO-03", "Office-Router-03", "router", "192.168.60.13", "online"),
    ("RTR-DEMO-04", "Edge-Router-04", "router", "192.168.60.14", "online"),
    ("RTR-DEMO-05", "Lab-Router-05", "router", "192.168.60.15", "offline"),
    ("SW-DEMO-01", "Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
    ("SW-DEMO-02", "Floor-Switch-02", "switch", "10.20.60.22", "online"),
    ("SW-DEMO-03", "Branch-Switch-03", "switch", "10.20.60.23", "offline"),
    ("SW-DEMO-04", "Lab-Switch-04", "switch", "10.20.60.24", "online"),
    ("SW-DEMO-05", "Access-Switch-05", "switch", "10.20.60.25", "online"),
    ("SRV-DEMO-01", "App-Server-01", "server", "172.16.60.31", "online"),
    ("SRV-DEMO-02", "Database-Server-02", "server", "172.16.60.32", "online"),
    ("SRV-DEMO-03", "Backup-Server-03", "server", "172.16.60.33", "offline"),
    ("SRV-DEMO-04", "File-Server-04", "server", "172.16.60.34", "online"),
    ("SRV-DEMO-05", "Monitoring-Server-05", "server", "172.16.60.35", "online"),
)


def seed_devices(session: Session) -> tuple[int, int]:
    repository = SQLAlchemyDeviceRepository(session)
    inserted = 0
    with repository.atomic():
        existing = session.execute(select(DeviceRow.device_id, DeviceRow.ip_address)).all()
        device_ids = {device_id for device_id, _ in existing}
        ip_addresses = {ip_address for _, ip_address in existing}

        for preferred_id, name, device_type, ip_address, status in DEMO_DEVICES:
            if ip_address in ip_addresses:
                continue

            device_id, suffix = preferred_id, 2
            while device_id in device_ids:
                device_id = f"{preferred_id}-{suffix}"
                suffix += 1

            repository.add_device(
                DeviceResponse(
                    device_id=device_id,
                    name=name,
                    device_type=device_type,
                    ip_address=ip_address,
                    status=status,
                )
            )
            device_ids.add(device_id)
            ip_addresses.add(ip_address)
            inserted += 1

    return inserted, len(DEMO_DEVICES) - inserted


def main() -> None:
    database.Base.metadata.create_all(bind=database.engine)
    with contextmanager(database.get_session)() as session:
        inserted, skipped = seed_devices(session)
    print(f"Device seed: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
