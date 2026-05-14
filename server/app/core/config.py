import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None  # type: ignore[misc,assignment]

from app.core.env_utils import (
    build_database_url_from_split_env,
    clean_optional_env,
    hydrate_database_env_from_file,
    load_dotenv_robust,
    normalize_database_url,
)

_env_path = Path(__file__).resolve().parents[2] / ".env"
# Только pytest выставляет WORKHUNTER_TESTING (tests/conftest.py). Так мы не подмешиваем
# server/.env в тесты и не полагаемся на sys.modules['_pytest'] — Cursor часто уже импортировал pytest.
_testing = os.environ.get("WORKHUNTER_TESTING") == "1"
if load_dotenv is not None and not _testing:
    load_dotenv_robust(_env_path, load_dotenv, override=True)
if not _testing:
    hydrate_database_env_from_file(_env_path)


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_path: str = "/auth"


def _database_url_from_env() -> str:
    """
    Только переменные окружения (после load_dotenv — из server/.env).
    Встроенных URL по умолчанию нет.
    """
    split = build_database_url_from_split_env()
    if split is not None:
        return normalize_database_url(split)
    raw = os.getenv("DATABASE_URL")
    if raw and raw.strip():
        return normalize_database_url(raw.strip())
    raise RuntimeError(
        "В server/.env не задано подключение к БД. Укажите DATABASE_URL или "
        "DATABASE_USER и DATABASE_NAME (при необходимости DATABASE_PASSWORD, "
        "DATABASE_HOST, DATABASE_PORT). См. env.example."
    )


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=_database_url_from_env(),
        jwt_secret=clean_optional_env(
            os.getenv("JWT_SECRET"),
            "change-me-in-production-use-long-random-string",
        ),
        access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
        refresh_token_expire_days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "14")),
    )
