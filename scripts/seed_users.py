import os
from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.config import load_local_env
from app.db import database
from app.db.models import UserRow
from app.repositories.user_repository import find_user_by_name
from app.security import hash_password

DEMO_ACCOUNTS = {"admin": "DEMO_ADMIN_PASSWORD", "viewer": "DEMO_VIEWER_PASSWORD"}


def seed_demo_users(session: Session, passwords: Mapping[str, str]) -> tuple[int, int]:
    database.begin_sqlite_transaction(session, immediate=True)
    missing = [username for username in DEMO_ACCOUNTS if find_user_by_name(session, username) is None]
    for username in missing:
        if not 12 <= len(passwords.get(username, "")) <= 128:
            variable = DEMO_ACCOUNTS[username]
            raise ValueError(f"Set {variable} locally to a password of 12–128 characters.")
    for username in missing:
        session.add(
            UserRow(username=username, role=username, hashed_password=hash_password(passwords[username]))
        )
    return len(missing), len(DEMO_ACCOUNTS) - len(missing)


def main() -> None:
    load_local_env()
    passwords = {username: os.getenv(variable, "") for username, variable in DEMO_ACCOUNTS.items()}
    database.Base.metadata.create_all(bind=database.engine)
    try:
        with database.SessionLocal.begin() as session:
            created, existing = seed_demo_users(session, passwords)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(f"Created {created} demo users. Skipped {existing} existing users.")


if __name__ == "__main__":
    main()
