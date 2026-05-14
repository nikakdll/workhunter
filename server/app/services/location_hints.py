"""Эвристики по городу / удалённой работе по тексту вакансии (API не всегда выставляет флаги)."""

from __future__ import annotations

import re

# Трудвсем, фрагменты выдачи Rabota и т.п.
_REMOTE_PATTERNS = re.compile(
    r"удал(ён|е)н(ая|о|ы| work)?|"
    r"удаленн(ая|о|ы)?|"
    r"дистанц(ионн)?|"
    r"home\s*office|"
    r"work\s*from\s*home|"
    r"\bremote\b|"
    r"\bwfh\b|"
    r"работа\s*из\s*дома|"
    r"не\s*привязан(а|ы)?\s*к\s*офису",
    re.IGNORECASE,
)


def text_suggests_remote_work(text: str) -> bool:
    """True, если по описанию/заголовку похоже на удалённый формат."""
    if not (text or "").strip():
        return False
    return bool(_REMOTE_PATTERNS.search(text))
