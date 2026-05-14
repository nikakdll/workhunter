"""Проверка: подключение к БД только из переменных окружения, без URL по умолчанию в коде."""

from __future__ import annotations

import pytest


def test_get_settings_raises_without_database_config(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.core.config as cfg

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_USER", raising=False)
    monkeypatch.delenv("DATABASE_NAME", raising=False)
    monkeypatch.delenv("DATABASE_PASSWORD", raising=False)
    monkeypatch.delenv("DATABASE_HOST", raising=False)
    monkeypatch.delenv("DATABASE_PORT", raising=False)
    cfg.get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="DATABASE"):
        cfg.get_settings()


def test_get_settings_accepts_database_url_after_cache_clear(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.core.config as cfg

    monkeypatch.delenv("DATABASE_USER", raising=False)
    monkeypatch.delenv("DATABASE_NAME", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    cfg.get_settings.cache_clear()

    url = cfg.get_settings().database_url
    assert url.startswith("sqlite:")
