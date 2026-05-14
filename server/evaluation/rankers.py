"""
Три стратегии ранжирования вакансий для сравнительного эксперимента.

RuleBasedRanker   — только пересечение навыков + позиция + уровень (без ML)
SemanticRanker    — только BERT cosine similarity (sentence-transformers)
HybridRanker      — взвешенная комбинация обоих (текущий production-режим)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.embedding_service import EmbeddingService
from app.services.matching_service import MatchingService


def _build_text(vacancy: dict) -> str:
    """Та же усечённая склейка, что в production (MatchingService.build_semantic_vacancy_text)."""
    return MatchingService.build_semantic_vacancy_text(vacancy)


# ─────────────────────────────────────────────
# 1. Rule-Based: только явные признаки
# ─────────────────────────────────────────────
class RuleBasedRanker:
    """
    Ранжирование без ML:
      score = skill_overlap * 0.70 + position_match * 0.20 + level_match * 0.10
    """

    name = "rule-based"

    def rank(
        self,
        resume_text: str,
        resume_skills: list[str],
        resume_positions: list[str],
        resume_level: str,
        vacancies: list[dict],
    ) -> list[dict]:
        skill_set = set(resume_skills)
        position_set = set(resume_positions)
        ranked = []

        for v in vacancies:
            v_skills = set(v.get("skills", []))
            skill_score = len(skill_set & v_skills) / len(v_skills) if v_skills else 0.0
            position_score = MatchingService._position_score(v.get("position", ""), position_set)
            level_score = (
                1.0
                if MatchingService._normalize_level(v.get("level", ""))
                == MatchingService._normalize_level(resume_level)
                else 0.0
            )
            score = skill_score * 0.70 + position_score * 0.20 + level_score * 0.10
            ranked.append({**v, "score": round(score, 6)})

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked


# ─────────────────────────────────────────────
# 2. Semantic-Only: только BERT cosine
# ─────────────────────────────────────────────
class SemanticRanker:
    """
    Ранжирование только по семантическому сходству BERT-эмбеддингов
    (sentence-transformers, без явных признаков навыков/позиции).
    """

    name = "semantic-only (BERT)"

    def rank(
        self,
        resume_text: str,
        resume_skills: list[str],
        resume_positions: list[str],
        resume_level: str,
        vacancies: list[dict],
    ) -> list[dict]:
        if not vacancies:
            return []

        profile = MatchingService.build_semantic_profile_resume(
            full_text=resume_text,
            skills=resume_skills,
            positions=resume_positions,
            desired_position_raw=None,
            summary=None,
        )
        vacancy_texts = [_build_text(v) for v in vacancies]
        sims = EmbeddingService.cosine_similarities(profile, vacancy_texts)

        ranked = []
        for v, sim in zip(vacancies, sims):
            ranked.append({**v, "score": round(float(sim), 6)})

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked


# ─────────────────────────────────────────────
# 3. Hybrid: production-режим
# ─────────────────────────────────────────────
class HybridRanker:
    """
    Текущий production-ранжировщик:
      score = semantic*0.55 + skills*0.30 + position*0.10 + level*0.05
    """

    name = "hybrid"

    def rank(
        self,
        resume_text: str,
        resume_skills: list[str],
        resume_positions: list[str],
        resume_level: str,
        vacancies: list[dict],
    ) -> list[dict]:
        ranked = MatchingService.rank_vacancies(
            resume_text=resume_text,
            resume_skills=resume_skills,
            resume_positions=resume_positions,
            resume_level=resume_level,
            vacancies=vacancies,
        )
        for item in ranked:
            item["score"] = item["relevance"] / 100
        return ranked
