"""
OAuth2 токен приложения HeadHunter (Client Credentials).

Документация: https://github.com/hhru/api/blob/master/docs/authorization.md
Переменные окружения: HH_CLIENT_ID, HH_CLIENT_SECRET (опционально).
Без них запросы к API идут только с User-Agent, как раньше.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

HH_TOKEN_URL = "https://api.hh.ru/token"

_default_ua = "WorkHunter/1.0 (workhunter.app@yandex.ru)"


def _user_agent() -> str:
    return (os.getenv("HH_USER_AGENT") or "").strip() or _default_ua


_lock = threading.Lock()
_cached_token: str | None = None
_cached_expires_at: float = 0.0


def clear_token_cache() -> None:
    """Сброс при 401 или смене учётных данных."""
    global _cached_token, _cached_expires_at
    with _lock:
        _cached_token = None
        _cached_expires_at = 0.0


def _fetch_token_uncached() -> tuple[str, int] | None:
    client_id = (os.getenv("HH_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("HH_CLIENT_SECRET") or "").strip()
    if not client_id or not client_secret:
        return None

    try:
        resp = requests.post(
            HH_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
            headers={
                "User-Agent": _user_agent(),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            timeout=20,
        )
        if not resp.ok:
            logger.warning(
                "HH token endpoint HTTP %s: %s",
                resp.status_code,
                (resp.text or "")[:200],
            )
            return None
        data: dict[str, Any] = resp.json()
        token = data.get("access_token")
        if not token or not isinstance(token, str):
            logger.warning("HH token response has no access_token")
            return None
        expires_in = int(data.get("expires_in") or 14 * 24 * 3600)
        return token, expires_in
    except Exception as exc:
        logger.warning("HH application token request failed: %s", exc)
        return None


def get_application_access_token() -> str | None:
    """Кэшированный access_token приложения (по expires_in, с запасом 60 с)."""
    global _cached_token, _cached_expires_at
    now = time.time()
    with _lock:
        if _cached_token and now < _cached_expires_at - 60:
            return _cached_token

    pair = _fetch_token_uncached()
    if not pair:
        return None
    token, expires_in = pair
    with _lock:
        _cached_token = token
        _cached_expires_at = now + max(120, expires_in)
    logger.info("HH application token cached, TTL ~%ss", expires_in)
    return token


def build_hh_request_headers() -> dict[str, str]:
    """Заголовки для запросов к api.hh.ru: User-Agent + при наличии Bearer."""
    h: dict[str, str] = {
        "User-Agent": _user_agent(),
        "Accept": "application/json",
        "Accept-Language": "ru-RU,ru;q=0.9",
    }
    token = get_application_access_token()
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h
