import pytest


def test_build_database_url_from_split_env_encodes_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_USER", "postgres")
    monkeypatch.setenv("DATABASE_NAME", "workhunter")
    monkeypatch.setenv("DATABASE_PASSWORD", "p@ss:w#rd/x")
    monkeypatch.delenv("DATABASE_HOST", raising=False)
    monkeypatch.delenv("DATABASE_PORT", raising=False)

    from app.core.env_utils import build_database_url_from_split_env

    url = build_database_url_from_split_env()
    assert url is not None
    assert url.startswith("postgresql+psycopg://")
    assert "@127.0.0.1:5432/workhunter" in url
    assert "p%40ss%3Aw%23rd%2Fx" in url


def test_build_database_url_from_split_env_returns_none_without_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_USER", raising=False)
    monkeypatch.setenv("DATABASE_NAME", "workhunter")

    from app.core.env_utils import build_database_url_from_split_env

    assert build_database_url_from_split_env() is None
