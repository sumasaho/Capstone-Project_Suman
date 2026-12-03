import os
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from secrets import token_urlsafe

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORS_ORIGINS = ("http://127.0.0.1:5173", "http://localhost:5173")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_SECONDS = 30 * 60


@dataclass(frozen=True)
class Settings:
    signing_key: str = field(repr=False)
    cors_origins: tuple[str, ...]


def load_local_env() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)


@cache
def get_settings() -> Settings:
    load_local_env()
    signing_key = os.getenv("JWT_SECRET_KEY", "").strip()
    if signing_key and len(signing_key.encode()) < 32:
        raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")
    origins = tuple(
        origin.strip()
        for origin in os.getenv("NETPULSE_CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS)).split(",")
        if origin.strip()
    )
    if "*" in origins:
        raise ValueError("NETPULSE_CORS_ORIGINS must list explicit origins")
    return Settings(signing_key or token_urlsafe(48), origins)
