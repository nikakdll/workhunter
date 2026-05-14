"""Тесты OAuth токена приложения HH (без реальных запросов к api.hh.ru)."""

import os
from unittest.mock import MagicMock, patch

import pytest

from app.services import hh_token


@pytest.fixture(autouse=True)
def clear_hh_cache():
    hh_token.clear_token_cache()
    yield
    hh_token.clear_token_cache()


def test_no_env_returns_no_bearer():
    for k in ("HH_CLIENT_ID", "HH_CLIENT_SECRET"):
        os.environ.pop(k, None)
    hh_token.clear_token_cache()
    h = hh_token.build_hh_request_headers()
    assert "Authorization" not in h
    assert "User-Agent" in h


@patch("app.services.hh_token.requests.post")
def test_token_caches_and_adds_bearer(mock_post):
    os.environ["HH_CLIENT_ID"] = "test_id"
    os.environ["HH_CLIENT_SECRET"] = "test_secret"
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.json.return_value = {
        "access_token": "tok123",
        "expires_in": 3600,
    }
    mock_post.return_value = mock_resp

    hh_token.clear_token_cache()
    h1 = hh_token.build_hh_request_headers()
    assert h1["Authorization"] == "Bearer tok123"
    h2 = hh_token.build_hh_request_headers()
    assert h2["Authorization"] == "Bearer tok123"
    assert mock_post.call_count == 1

    del os.environ["HH_CLIENT_ID"]
    del os.environ["HH_CLIENT_SECRET"]
