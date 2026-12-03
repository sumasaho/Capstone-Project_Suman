from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.config import JWT_ALGORITHM, get_settings
from app.db import database
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token, hash_password
from scripts.seed_users import seed_demo_users

ADMIN_PASSWORD = "local-test-admin-password"
VIEWER_PASSWORD = "local-test-viewer-password"
DEVICE = {
    "device_id": "RTR-AUTH-TEST",
    "name": "Isolated auth router",
    "device_type": "router",
    "ip_address": "192.0.2.20",
}


@pytest.fixture(scope="module")
def password_hashes() -> dict[str, str]:
    return {"admin": hash_password(ADMIN_PASSWORD), "viewer": hash_password(VIEWER_PASSWORD)}


@pytest.fixture
def secured(tmp_path, monkeypatch, password_hashes) -> Iterator[tuple[TestClient, dict[str, int]]]:
    engine = database.create_sqlite_engine(f"sqlite:///{tmp_path / 'auth-test.db'}")
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    with TestClient(app) as client:
        with factory.begin() as session:
            for role, saved_hash in password_hashes.items():
                session.add(UserRow(username=role, role=role, hashed_password=saved_hash))
            session.flush()
            identities = {user.username: user.id for user in session.scalars(select(UserRow))}
        yield client, identities


def bearer(user_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def assert_unauthorized(response) -> None:
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {"detail": "Invalid or missing credentials."}


@pytest.mark.parametrize(("username", "password"), [("admin", ADMIN_PASSWORD), ("viewer", VIEWER_PASSWORD)])
def test_login_profile_and_expiration(secured, username, password) -> None:
    client, identities = secured
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    token = response.json()
    assert token["token_type"] == "bearer"
    assert token["expires_in"] == 1800
    claims = jwt.decode(token["access_token"], get_settings().signing_key, algorithms=[JWT_ALGORITHM])
    assert claims["sub"] == str(identities[username])
    assert claims["exp"] - claims["iat"] == 1800
    profile = client.get("/auth/me", headers={"Authorization": f"Bearer {token['access_token']}"})
    assert profile.status_code == 200
    assert profile.headers["cache-control"] == "no-store"
    assert set(profile.json()) == {"id", "username", "role", "is_active", "created_at"}
    assert profile.json()["role"] == username
    assert profile.json()["created_at"].endswith("Z")


def test_invalid_credentials_are_generic_and_malformed_hash_is_safe(secured) -> None:
    client, identities = secured
    for username in ("admin", "unknown"):
        assert_unauthorized(client.post("/auth/login", json={"username": username, "password": "wrong"}))
    with database.SessionLocal.begin() as session:
        session.get(UserRow, identities["admin"]).hashed_password = "$argon2id$corrupt"
    assert_unauthorized(
        client.post("/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    )


def test_missing_tampered_expired_and_wrong_algorithm_tokens(secured) -> None:
    client, identities = secured
    for path in ("/devices", "/devices/summary", "/devices/unknown/probe", "/alerts", "/analytics/devices"):
        assert_unauthorized(client.get(path))
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200

    user_id = identities["admin"]
    original = create_access_token(user_id)
    header, payload, signature = original.split(".")
    tampered = ".".join((header, payload, ("a" if signature[0] != "a" else "b") + signature[1:]))
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)}
    expired = jwt.encode(claims, get_settings().signing_key, algorithm=JWT_ALGORITHM)
    claims["exp"] = now + timedelta(minutes=1)
    wrong_algorithm = jwt.encode(claims, get_settings().signing_key, algorithm="HS384")
    absent_claim = jwt.encode({"sub": str(user_id), "exp": claims["exp"]}, get_settings().signing_key)
    for token in (tampered, expired, wrong_algorithm, absent_claim, "malformed"):
        assert_unauthorized(client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}))


def test_current_active_role_is_enforced_and_deleted_identity_cannot_reuse_token(secured, password_hashes) -> None:
    client, identities = secured
    headers = bearer(identities["admin"])
    with database.SessionLocal.begin() as session:
        session.get(UserRow, identities["admin"]).role = "viewer"
    assert client.post("/devices", json=DEVICE, headers=headers).status_code == 403
    with database.SessionLocal.begin() as session:
        session.get(UserRow, identities["admin"]).is_active = False
    assert_unauthorized(client.get("/auth/me", headers=headers))
    assert_unauthorized(client.post("/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}))
    with database.SessionLocal.begin() as session:
        session.delete(session.get(UserRow, identities["admin"]))
    with database.SessionLocal.begin() as session:
        replacement = UserRow(username="admin", role="admin", hashed_password=password_hashes["admin"])
        session.add(replacement)
        session.flush()
        assert replacement.id != identities["admin"]
    assert_unauthorized(client.get("/auth/me", headers=headers))


def test_read_roles_and_admin_only_registration_and_updates(secured) -> None:
    client, identities = secured
    admin = bearer(identities["admin"])
    viewer = bearer(identities["viewer"])
    assert_unauthorized(client.post("/devices", json=DEVICE))
    assert client.post("/devices", json=DEVICE, headers=viewer).status_code == 403
    registered = client.post("/devices", json=DEVICE, headers=admin)
    assert registered.status_code == 201
    assert registered.json()["device_id"] == DEVICE["device_id"]
    assert client.post("/devices", json=DEVICE, headers=admin).status_code == 409
    path = f"/devices/{DEVICE['device_id']}"
    assert client.patch(path + "/status", json={"status": "offline"}, headers=viewer).status_code == 403
    assert client.patch(path + "/status", json={"status": "offline"}, headers=admin).status_code == 200
    assert client.get(path, headers=viewer).json()["status"] == "offline"
    assert client.get(path + "/probe", headers=viewer).json()["simulated"] is True
    assert client.get("/analytics/devices", headers=viewer).status_code == 200
    assert len(client.get("/alerts", headers=viewer).json()) == 1


def test_validation_keeps_secret_input_out_of_responses_and_logs(secured, capsys) -> None:
    client, identities = secured
    marker = "FAKE-SENSITIVE-INPUT" * 10
    result = client.post("/auth/login", json={"username": "admin", "password": marker})
    assert result.status_code == 422
    assert result.json()["detail"][0]["loc"] == ["body", "password"]
    assert marker not in result.text
    invalid = client.post("/devices", json={**DEVICE, "name": " ", "ip_address": "wrong"}, headers=bearer(identities["admin"]))
    assert invalid.status_code == 422
    assert {error["loc"][-1] for error in invalid.json()["detail"]} == {"name", "ip_address"}
    assert marker not in capsys.readouterr().out


def test_security_headers_and_explicit_cors_origins(secured) -> None:
    client, _ = secured
    response = client.get("/devices", headers={"Origin": "http://127.0.0.1:5173"})
    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5173"
    assert "X-Request-ID" in response.headers["Access-Control-Expose-Headers"]
    for origin, code in [("http://localhost:5173", 200), ("https://example.invalid", 400)]:
        preflight = client.options(
            "/devices",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert preflight.status_code == code


def test_user_uniqueness_and_repeatable_seed(secured) -> None:
    client, identities = secured
    with database.SessionLocal.begin() as session:
        assert seed_demo_users(session, {}) == (0, 2)
    with pytest.raises(IntegrityError):
        with database.SessionLocal.begin() as session:
            session.add(UserRow(username="viewer", role="viewer", hashed_password="unused-hash"))
    with database.SessionLocal.begin() as session:
        session.delete(session.get(UserRow, identities["viewer"]))
    with database.SessionLocal.begin() as session:
        assert seed_demo_users(session, {"viewer": VIEWER_PASSWORD}) == (1, 1)
    assert client.get("/auth/me", headers=bearer(identities["admin"])).status_code == 200
