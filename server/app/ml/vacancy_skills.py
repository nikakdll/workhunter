"""
Извлечение навыков из текста вакансии (отдельно от резюме).

Для описаний с Трудвсем/HH нельзя использовать полный ResumeAnalyzer.extract_skills:
он тянет русские фразы и обрывки предложений в «навыки».
Здесь: словарь SKILL_ALIASES + строго отфильтрованные латинские токены из extract_raw_skills.
"""

from __future__ import annotations

import re

from app.ml.preprocessing import normalize_text
from app.ml.skill_dictionary import SKILL_ALIASES
from app.ml.skill_matcher import extract_raw_skills

CANONICAL_SKILLS = frozenset(SKILL_ALIASES.keys())

# Льготы и «шум» из описаний вакансий (не технологии)
_EN_ROLE_NOISE = frozenset({
    "developer", "engineer", "senior", "junior", "middle", "intern",
    "team", "lead", "manager", "specialist", "programmer", "architect",
})

_RU_BLOCKLIST = frozenset({
    "дмс", "дит", "их", "зоны", "части", "работа", "команде", "обсуждении",
    "архитектурных", "дизайнерами", "сбера", "настраивать", "обратной",
    "получения", "приемки", "сопровождение", "бесплатная", "детский",
    "написание", "соблюдение", "выявления", "дня", "другие", "занимается",
    "компанией", "личного", "постоянного", "скидки", "точки", "устранения",
    "инфраструктуры", "кабинет", "документирование", "мега", "самокат",
    "еаптека",
    "сбор", "сбора", "ищем", "ищет", "ищут", "требуется", "нужен", "нужна",
    "знание", "знания", "опыт", "опыта", "команда", "проект", "проекта",
    "задач", "задачи", "умение", "умения",
})

_JSONISH = re.compile(
    r"(experience|requirements?|skills?)\s*[:=]\s*\d+|['\"]\s*\w+\s*:\s*\d",
    re.IGNORECASE,
)


def scrub_vacancy_text(text: str) -> str:
    """Убирает фрагменты JSON/словарей из текста API, попадающие в описание."""
    if not text:
        return ""
    t = text
    t = re.sub(r"\{[^{}]{0,800}\}", " ", t)
    t = re.sub(r"\[[^\]]{0,800}\]", " ", t)
    t = _JSONISH.sub(" ", t)
    t = re.sub(r"['\"]\s*\w+\s*:\s*\d+\s*\}?", " ", t)
    return t


def filter_plausible_skill_token(t: str) -> bool:
    """
    Оставляет только короткие токены, похожие на технологии:
    минимум 2 латинские буквы или известные короткие теги; отсекает русские фразы и обрывки.
    """
    t = t.strip()
    if not t or len(t) < 2 or len(t) > 48:
        return False
    if any(c in t for c in "{}'\"\\"):
        return False
    if t.count("(") != t.count(")"):
        return False
    if _JSONISH.search(t):
        return False
    words = t.split()
    if len(words) > 3:
        return False

    lat = sum(1 for c in t if "a" <= c <= "z" or "A" <= c <= "Z")
    cyr = sum(1 for c in t if "\u0400" <= c <= "\u04ff" or c in "ёЁ")

    if t.lower() in _RU_BLOCKLIST:
        return False
    if t.lower() in _EN_ROLE_NOISE:
        return False

    # «Сырые» токены только на кириллице (обрывки слов, дити, требуется) — не навыки;
    # русские теги допускаются через словарь SKILL_ALIASES (канон + алиас).
    if lat == 0 and cyr > 0 and not any(ch.isdigit() for ch in t):
        return False

    if lat >= 2:
        return True

    if lat == 1 and len(t) <= 4:
        return t in {"C", "R", "go"} or "/" in t

    return False


def filter_vacancy_skill_for_match(s: str) -> bool:
    """Для карточки вакансии: канонические навыки из словаря + отфильтрованный raw."""
    t = s.strip()
    if not t:
        return False
    if t in CANONICAL_SKILLS:
        return True
    return filter_plausible_skill_token(t)


def extract_skills_for_vacancy(text: str) -> list[str]:
    """
    Навыки для сопоставления с резюме: словарные совпадения + отфильтрованный raw.
    """
    text = scrub_vacancy_text(text or "")
    normalized = normalize_text(text)
    found: set[str] = set()

    for canonical, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            pattern = r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)"
            if re.search(pattern, normalized):
                found.add(canonical)
                break

    for raw in extract_raw_skills(text):
        if filter_plausible_skill_token(raw):
            found.add(raw.strip())

    return sorted(found, key=str.lower)


def filter_vacancy_skill_list(skills: list[str]) -> list[str]:
    """Убирает шум из уже собранного списка (например после HH key_skills)."""
    return [s for s in skills if filter_vacancy_skill_for_match(s)]


def is_title_echo_skill(skill: str, vacancy_title: str | None) -> bool:
    """Скрывает «навык», совпадающий с названием вакансии (часто попадает из словаря)."""
    if not vacancy_title or not skill:
        return False
    s = skill.strip().lower()
    t = vacancy_title.strip().lower()
    if len(s) < 4:
        return False
    return s == t or (len(s) <= len(t) + 2 and s in t and len(s) > 10)
