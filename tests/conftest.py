from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.db.models import UserRow
from app.security import create_access_token, hash_password


@pytest.fixture(scope="session")
def _test_admin_hash() -> str:
    return hash_password("netpulse-isolated-test-admin")


@pytest.fixture
def authenticate_test_admin(_test_admin_hash: str) -> Callable[[TestClient], None]:
    def authenticate(client: TestClient) -> None:
        with database.SessionLocal.begin() as session:
            admin = UserRow(username="test-admin", role="admin", hashed_password=_test_admin_hash)
            session.add(admin)
            session.flush()
            client.headers["Authorization"] = f"Bearer {create_access_token(admin.id)}"

    return authenticate
