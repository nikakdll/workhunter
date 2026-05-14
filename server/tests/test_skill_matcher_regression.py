"""
Регрессия SkillMatcher: ожидаемое поведение не должно ломаться при смене порогов/эмбеддера.
Точные совпадения и подстрока (min 4) не требуют BERT; семантика «js» / «TypeScript» — при наличии SBERT.
"""

import pytest

from app.ml.skill_matcher import (
    SkillMatcher,
    _MIN_SUBSTR_FOR_FLOOR,
    _SIMILARITY_THRESHOLD,
    _SUBSTRING_MATCH_FLOOR,
)


def test_all_exact_hundred_percent():
    m, miss, s = SkillMatcher.match(
        ["Python", "FastAPI"],
        ["Python", "FastAPI"],
    )
    assert s == 1.0
    assert not miss
    assert set(m) == {"Python", "FastAPI"}


def test_empty_resume_zero_score():
    m, miss, s = SkillMatcher.match([], ["Python", "Django"])
    assert s == 0.0
    assert m == []


def test_substring_postgres_variants():
    """postgres ⊂ postgresql; буст подстроки >= порога."""
    m, _miss, _s = SkillMatcher.match(
        ["PostgreSQL", "SQL"],
        ["Postgres", "Redis"],
    )
    assert "Postgres" in m


def test_constants_sanity():
    assert _SUBSTRING_MATCH_FLOOR >= _SIMILARITY_THRESHOLD
    assert _MIN_SUBSTR_FOR_FLOOR >= 3


def test_one_of_three_matched():
    m, _miss, s = SkillMatcher.match(
        ["Python", "Git"],
        ["Python", "Django", "Flask"],
    )
    assert "Python" in m
    if len(m) == 1:
        assert s == pytest.approx(1 / 3, rel=0.01)


def test_git_substring_does_not_force_gitlab():
    """Короткий префикс (git) не даёт 1.5-совпадение с GitLab — max 3 < MIN."""
    m, _miss, _s = SkillMatcher.match(
        ["Git"],
        ["GitLab", "Git"],
    )
    assert "Git" in m
    assert "GitLab" not in m


def test_match_accepts_custom_threshold():
    m, miss, s = SkillMatcher.match(
        ["Xython", "Yjango"],
        ["Xython", "Yjango", "Zelery"],
        threshold=0.99,
    )
    assert s == pytest.approx(2 / 3, rel=0.01)
    assert "Zelery" in miss
