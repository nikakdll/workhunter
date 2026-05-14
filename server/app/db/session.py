import os
from collections.abc import Generator

# Единый клиентский charset для libpq (актуально и для psycopg 3).
os.environ.setdefault("PGCLIENTENCODING", "UTF8")

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.engine_factory import create_engine_from_database_url

settings = get_settings()
engine = create_engine_from_database_url(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
