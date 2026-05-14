"""
Регрессия: порядок и breakdown ранжирования при фиксированных семантических оценках.
"""

import logging

import pytest

from app.services.embedding_service import EmbeddingService
from app.services.matching_service import MatchingService


def _three_vacancies():
    return [
        {
            "id": "low_sem",
            "title": "Python",
            "company": "A",
            "source": "HeadHunter",
            "position": "Python",
            "level": "Middle",
            "description": "x",
            "skills": ["Python", "Django"],
        },
        {
            "id": "hi_sem",
            "title": "Python",
            "company": "B",
            "source": "HeadHunter",
            "position": "Python",
            "level": "Middle",
            "description": "x",
            "skills": ["Python", "Django"],
        },
        {
            "id": "mid_sem",
            "title": "Python",
            "company": "C",
            "source": "HeadHunter",
            "position": "Python",
            "level": "Middle",
            "description": "x",
            "skills": ["Python", "Django"],
        },
    ]


def test_order_follows_mocked_semantic_score(monkeypatch):
    # _semantic_scores передаёт в cosine_similarities список строк, порядок = порядок vacancies.
    def fake_cosine(_q, docs: list) -> list[float]:
        n = len(docs)
        if n == 3:
            return [0.05, 0.99, 0.5]  # низко / макс / средне (как _three_vacancies)
        return [0.5] * n

    monkeypatch.setattr(
        EmbeddingService, "cosine_similarities", staticmethod(fake_cosine)
    )
    # Фиксированные веса из 5 чисел, чтобы сравнение на семантике не перебивалось.
    monkeypatch.setattr(
        "app.services.matching_service._load_learned_weights",
        lambda: [0.5, 0.2, 0.1, 0.1, 0.1],
    )

    vacs = _three_vacancies()
    ranked = MatchingService.rank_vacancies(
        resume_text="Python Django developer Middle",
        resume_skills=["Python", "Django"],
        resume_positions=["Python"],
        resume_level="Middle",
        vacancies=vacs,
        resume_city=None,
        resume_summary="",
    )
    by_rel = sorted(ranked, key=lambda v: -float(v["relevance"]))
    assert by_rel[0]["id"] == "hi_sem"
    assert by_rel[1]["id"] == "mid_sem"
    assert by_rel[2]["id"] == "low_sem"


def test_debug_logs_first_three_vacancies(caplog, monkeypatch):
    def fake_cosine(_q, _docs):
        return [0.5, 0.5, 0.5]

    monkeypatch.setattr(
        EmbeddingService, "cosine_similarities", staticmethod(fake_cosine)
    )
    monkeypatch.setattr(
        "app.services.matching_service._load_learned_weights",
        lambda: [0.5, 0.2, 0.1, 0.1, 0.1],
    )
    caplog.set_level(logging.DEBUG, logger="app.services.matching_service")

    MatchingService.rank_vacancies(
        resume_text="t",
        resume_skills=["Python"],
        resume_positions=["Dev"],
        resume_level="Middle",
        vacancies=_three_vacancies()[:2],
        resume_summary="",
    )
    assert any("rank_vacancy idx=" in r.message for r in caplog.records)
