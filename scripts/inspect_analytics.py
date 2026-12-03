import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import SessionLocal
from app.repositories.analytics_repository import AnalyticsRepository


def main() -> None:
    with SessionLocal() as session:
        for label, steps in AnalyticsRepository(session).inspect_query_plans().items():
            print(label)
            for step in steps:
                print(f"  {step}")


if __name__ == "__main__":
    main()
