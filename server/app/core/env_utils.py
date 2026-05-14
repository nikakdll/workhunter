"""
Устойчивая загрузка переменных окружения и нормализация DATABASE_URL.

На Windows типичны: .env в CP1251, BOM в начале строки, «умные» кавычки из редакторов —
из‑за этого драйвер БД может получить некорректную строку подключения.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Callable
from urllib.parse import quote_plus

_DB_ENV_KEYS = frozenset(
    {
        "DATABASE_URL",
        "DATABASE_USER",
        "DATABASE_PASSWORD",
        "DATABASE_NAME",
        "DATABASE_HOST",
        "DATABASE_PORT",
    }
)


def normalize_database_url(url: str) -> str:
    """Убирает BOM, обёрточные кавычки и типографские символы из строки подключения."""
    url = url.strip()
    if url.startswith("\ufeff"):
        url = url.lstrip("\ufeff")
    if len(url) >= 2 and url[0] == url[-1] and url[0] in "\"'":
        url = url[1:-1].strip()
    for bad, good in (
        ("\u201c", '"'),
        ("\u201d", '"'),
        ("\u2018", "'"),
        ("\u2019", "'"),
    ):
        url = url.replace(bad, good)
    return url.strip()


def build_database_url_from_split_env() -> str | None:
    """
    Собирает URL из DATABASE_* без ручного процент-кодирования пароля.

    Если в пароле есть @ : / ? # и т.п., одна строка DATABASE_URL часто разбирается неверно.
    При заданных DATABASE_USER и DATABASE_NAME эта схема имеет приоритет над DATABASE_URL.
    """
    user = (os.getenv("DATABASE_USER") or "").strip()
    db = (os.getenv("DATABASE_NAME") or "").strip()
    if not user or not db:
        return None
    pw = os.getenv("DATABASE_PASSWORD", "") if "DATABASE_PASSWORD" in os.environ else ""
    host = (os.getenv("DATABASE_HOST") or "127.0.0.1").strip()
    port = (os.getenv("DATABASE_PORT") or "5432").strip()
    return (
        f"postgresql+psycopg://{quote_plus(user)}:{quote_plus(pw)}"
        f"@{host}:{port}/{quote_plus(db)}"
    )


def clean_optional_env(value: str | None, default: str) -> str:
    """Обрезка пробелов и BOM для строк из .env."""
    if value is None:
        return default
    v = value.strip()
    if v.startswith("\ufeff"):
        v = v.lstrip("\ufeff")
    return v


def load_dotenv_robust(
    path: Path,
    load_dotenv: Callable[..., bool],
    *,
    override: bool = False,
) -> None:
    """
    Пробует несколько кодировок при чтении .env (частая причина сбоев на Windows).

    override=True: значения из .env перезаписывают уже существующие переменные окружения.
    Нужно под uvicorn --reload на Windows: дочерний процесс может наследовать пустые
    DATABASE_* из родителя, а python-dotenv по умолчанию их не заменяет.
    """
    if not path.is_file():
        return
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            load_dotenv(path, encoding=enc, override=override)
            return
        except UnicodeDecodeError:
            continue
    text = path.read_bytes().decode("latin-1")
    load_dotenv(stream=io.StringIO(text), override=override)


def hydrate_database_env_from_file(path: Path) -> None:
    """
    Принудительно подставляет DATABASE_* / DATABASE_URL из файла в os.environ.

    Обходит случаи, когда полный load_dotenv не отрабатывает как ожидается, а также
    когда Cursor/IDE уже загрузил pytest в интерпретатор (_pytest в sys.modules)
    и отключилась прежняя эвристика «мы под pytest».
    """
    if not path.is_file():
        return
    text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "cp1251", "utf-16", "utf-16-le"):
        try:
            text = path.read_text(encoding=enc)
            break
        except (UnicodeDecodeError, LookupError, OSError):
            continue
    if text is None:
        text = path.read_bytes().decode("latin-1")

    try:
        from dotenv import dotenv_values
    except ImportError:
        return

    vals = dotenv_values(stream=io.StringIO(text))
    for k in _DB_ENV_KEYS:
        if k not in vals:
            continue
        v = vals[k]
        if v is None:
            continue
        os.environ[k] = v.strip()
