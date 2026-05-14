from __future__ import annotations

import os
from pathlib import Path

# Маркер для app.core.config: не читать server/.env (там Postgres), использовать SQLite ниже.
os.environ["WORKHUNTER_TESTING"] = "1"

# До импорта приложения: лёгкий SQLite, чтобы pytest не требовал поднятый PostgreSQL.
if not os.environ.get("DATABASE_URL", "").startswith("postgresql"):
    _db = Path(__file__).resolve().parent.parent / "pytest_workhunter.sqlite"
    if _db.is_file():
        _db.unlink()
    os.environ["DATABASE_URL"] = f"sqlite:///{_db.as_posix()}"
os.environ.setdefault("JWT_SECRET", "pytest-jwt-secret-minimum-32-chars-long!")
