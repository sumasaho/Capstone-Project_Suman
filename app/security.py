from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

from app.config import ACCESS_TOKEN_SECONDS, JWT_ALGORITHM, get_settings

_passwords = PasswordHash.recommended()
_dummy_hash = _passwords.hash(token_urlsafe(32))


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(password: str, saved_hash: str | None) -> bool:
    try:
        matches = _passwords.verify(password, saved_hash or _dummy_hash)
    except (HashVerificationError, UnknownHashError):
        return False
    return saved_hash is not None and matches


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS)},
        get_settings().signing_key,
        algorithm=JWT_ALGORITHM,
    )


def token_user_id(token: str) -> int:
    claims = jwt.decode(
        token,
        get_settings().signing_key,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "iat", "exp"]},
    )
    subject = claims["sub"]
    if not isinstance(subject, str) or not subject.isascii() or not subject.isdecimal():
        raise jwt.InvalidTokenError("Invalid subject")
    if not 1 <= len(subject) <= 19:
        raise jwt.InvalidTokenError("Invalid subject")
    user_id = int(subject)
    if not 1 <= user_id <= 2**63 - 1:
        raise jwt.InvalidTokenError("Invalid subject")
    return user_id
