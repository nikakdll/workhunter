"""Сборка SQLAlchemy engine из DATABASE_URL."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url


def create_engine_from_database_url(database_url: str, *, pool_pre_ping: bool = True) -> Engine:
    """
    Драйвер по умолчанию для Postgres — psycopg 3 (пакет ``psycopg``).

    На связке Python 3.13 + Windows ``psycopg2`` нередко падает с UnicodeDecodeError
    внутри ``connect()`` при обработке ответа libpq. Совместимость со старыми ``.env``:
    строку ``postgresql+psycopg2://...`` автоматически переводим на ``postgresql+psycopg``.
    """
    url = make_url(database_url)
    if url.drivername.startswith("postgresql") and url.drivername.endswith("+psycopg2"):
        url = url.set(drivername="postgresql+psycopg")

    return create_engine(url, pool_pre_ping=pool_pre_ping)
