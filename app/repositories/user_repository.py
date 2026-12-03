from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UserRow


def find_user_by_name(session: Session, username: str) -> UserRow | None:
    return session.scalar(select(UserRow).where(UserRow.username == username))
