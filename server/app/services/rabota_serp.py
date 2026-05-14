"""
Парсинг HTML-страницы поиска Rabota.ru (SSR, без отдельного публичного JSON API).

Сайт отдаёт 403 на «ботоподобные» User-Agent; нужен типичный браузерный заголовок.
Вёрстка менялась — при поломке отредактируйте _CARD_HEAD и _FIELD-регулярки.
"""

from __future__ import annotations

import html as html_mod
import logging
import re
from typing import Any
from urllib.parse import quote_plus, urlencode

import requests

from app.services.location_hints import text_suggests_remote_work

logger = logging.getLogger(__name__)

RABOTA_BASE = "https://www.rabota.ru"
# Qrator / WAF: без браузерного User-Agent — часто 403
RABOTA_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.5",
}

_CARD_KEY_RE = re.compile(r'data-key="(\d+):r-vacancy-preview-card"')
_TITLE_RE = re.compile(
    r'class="vacancy-preview-card__title"[^>]*>\s*<a[^>]*>\s*([^<]+?)\s*</a>',
    re.DOTALL | re.IGNORECASE,
)
_DESC_RE = re.compile(
    r'class="vacancy-preview-card__short-description"[^>]*>([^<]+)</div>',
    re.DOTALL | re.IGNORECASE,
)
_COMPANY_RE = re.compile(
    r'class="vacancy-preview-card__company-name"[^>]*>.*?<a[^>]*>\s*([^<]+?)\s*</a>',
    re.DOTALL | re.IGNORECASE,
)
_ADDRESS_RE = re.compile(
    r'class="vacancy-preview-location__address-text"[^>]*>\s*([^<]+?)\s*</span>',
    re.DOTALL | re.IGNORECASE,
)


def _clean(s: str) -> str:
    t = html_mod.unescape(s or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _card_remote(rich_text: str) -> bool:
    if "md-home" in rich_text:  # иконка «дом» у удалёнки
        return True
    m = _ADDRESS_RE.search(rich_text)
    if m:
        addr = m.group(1).lower()
        if any(
            w in addr
            for w in (
                "удален",
                "удалён",
                "дистанц",
                "remote",
                "home",
            )
        ):
            return True
    t = (rich_text or "").lower()
    if text_suggests_remote_work(t):
        return True
    return False


# Полный текст вакансии на странице /vacancy/{id}/ (для извлечения стека из «Мы ждём…»)
_DESCRIPTION_BLOCK = re.compile(
    r'<div[^>]*\bitemprop="description"[^>]*>([\s\S]*?)</div>\s*<!---->\s*<div class="vacancy-card-questions"',
    re.IGNORECASE,
)
_DESCRIPTION_FALLBACK = re.compile(
    r'<div[^>]*\bitemprop="description"[^>]*>([\s\S]*?)</div>\s*<div[^>]*\bclass="vacancy-locations',
    re.IGNORECASE,
)


def extract_vacancy_description_html(detail_page_html: str) -> str:
    """HTML-фрагмент описания (списки, strong); дальше чистить через VacancyService._clean_html."""
    if not detail_page_html:
        return ""
    m = _DESCRIPTION_BLOCK.search(detail_page_html)
    if not m:
        m = _DESCRIPTION_FALLBACK.search(detail_page_html)
    if not m:
        return ""
    return m.group(1).strip()


def fetch_rabota_vacancy_detail_html(vacancy_id: str, timeout: int = 16) -> str:
    """
    Загружает страницу вакансии и возвращает HTML-описание (без шапки сайта).
    Пустая строка при ошибке сети или смене вёрстки.
    """
    url = f"{RABOTA_BASE}/vacancy/{vacancy_id}/"
    try:
        resp = requests.get(url, headers=RABOTA_HEADERS, timeout=timeout)
        if resp.status_code != 200:
            logger.warning("Rabota.ru vacancy %s: HTTP %s", vacancy_id, resp.status_code)
            return ""
        return extract_vacancy_description_html(resp.text)
    except requests.RequestException as exc:
        logger.warning("Rabota.ru vacancy detail %s: %s", vacancy_id, exc)
        return ""


def parse_rabota_serp_html(page_html: str) -> list[dict[str, Any]]:
    """
    Возвращает сырые карточки: id, title, description, company, address_text, is_remote, url.
    """
    if not page_html or "vacancy-preview-card" not in page_html:
        return []

    markers = list(_CARD_KEY_RE.finditer(page_html))
    out: list[dict[str, Any]] = []
    for i, m in enumerate(markers):
        vid = m.group(1)
        start = m.start()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(page_html)
        block = page_html[start:end]

        tm = _TITLE_RE.search(block)
        title = _clean(tm.group(1)) if tm else ""
        dsm = _DESC_RE.search(block)
        desc = _clean(dsm.group(1)) if dsm else ""
        cm = _COMPANY_RE.search(block)
        company = _clean(cm.group(1)) if cm else "Нет данных"
        am = _ADDRESS_RE.search(block)
        address = _clean(am.group(1)) if am else ""

        out.append(
            {
                "id": vid,
                "title": title,
                "description": desc,
                "company": company,
                "address_text": address,
                "is_remote": _card_remote(block),
                "url": f"{RABOTA_BASE}/vacancy/{vid}/",
            }
        )
    return out


def fetch_rabota_serp(
    search_query: str,
    city: str | None = None,
    timeout: int = 18,
) -> list[dict[str, Any]]:
    """
    GET страницы /vacancy с query. Город в API Rabota в URL нестабилен — при необходимости
    добавляем к текстовому запросу.
    """
    q = (search_query or "").strip() or "разработчик"
    if city and city.strip():
        q = f"{q} {city.strip()}"
    params = {"query": q}
    url = f"{RABOTA_BASE}/vacancy?{urlencode(params, quote_via=quote_plus)}"
    try:
        resp = requests.get(url, headers=RABOTA_HEADERS, timeout=timeout)
        if resp.status_code != 200:
            logger.warning("Rabota.ru SERP HTTP %s for %s", resp.status_code, url)
            return []
        return parse_rabota_serp_html(resp.text)
    except requests.RequestException as exc:
        logger.warning("Rabota.ru fetch failed: %s", exc)
        raise
