from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from app.db.database import Base, create_sqlite_engine
from app.db.models import DeviceRow


def main() -> None:
    device_id = "DEMO-001"
    with TemporaryDirectory(prefix="netpulse-crud-") as directory:
        database = Path(directory) / "crud-demo.db"
        url = URL.create("sqlite", database=str(database))
        engine = create_sqlite_engine(str(url))
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session:
                session.add(
                    DeviceRow(
                        device_id=device_id,
                        name="Demo Switch",
                        device_type="switch",
                        ip_address="192.0.2.10",
                        status="offline",
                    )
                )
                session.commit()
                print(f"Create: inserted and committed {device_id}.")

                device = session.scalars(
                    select(DeviceRow).where(DeviceRow.device_id == device_id)
                ).one()
                print(f"Read: found {device.name} with status {device.status}.")

                device.status = "online"
                session.commit()
                print(f"Update: saved the new {device.status} status.")

                session.delete(device)
                session.commit()

            with Session(engine) as session:
                if session.get(DeviceRow, device_id) is not None:
                    raise RuntimeError(f"Delete did not remove {device_id}")
                print(f"Delete: confirmed {device_id} is absent in a fresh session.")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
