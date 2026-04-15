from __future__ import annotations

import json
import logging
from pathlib import Path

from app.services.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

_WEIGHTS_PATH = Path(__file__).resolve().parents[2] / "models" / "ranker_weights.json"


_cached_weights: list[float] | None = None
_weights_loaded: bool = False


def _load_learned_weights() -> list[float] | None:
    """Загружает обученные веса из ranker_weights.json (кешируется)."""
    global _cached_weights, _weights_loaded
    if _weights_loaded:
        return _cached_weights
    _weights_loaded = True
    try:
        if _WEIGHTS_PATH.exists():
            with open(_WEIGHTS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            weights = data.get("normalized_weights")
            if weights and len(weights) == 4:
                logger.info("Loaded learned ranking weights: %s", weights)
                _cached_weights = weights
                return weights
    except Exception as exc:
        logger.warning("Failed to load learned weights: %s", exc)
    return None


class MatchingService:
    @staticmethod
    def _normalize_level(level_value: str) -> str:
        value = (level_value or "").lower()
        if "intern" in value or "стаж" in value:
            return "Intern"
        if "junior" in value or "1" in value:
            return "Junior"
        if "middle" in value or "3" in value:
            return "Middle"
        if "senior" in value or "6" in value:
            return "Senior"
        return "Unknown"

    @staticmethod
    def _position_score(vacancy_position: str, resume_positions: set[str]) -> float:
        if not vacancy_position or not resume_positions:
            return 0.0

        vacancy_tokens = {token.lower() for token in vacancy_position.split() if len(token) > 2}
        if not vacancy_tokens:
            return 0.0

        best_overlap = 0.0
        for resume_position in resume_positions:
            resume_tokens = {token.lower() for token in resume_position.split() if len(token) > 2}
            if not resume_tokens:
                continue
            overlap = len(vacancy_tokens & resume_tokens) / len(resume_tokens)
            best_overlap = max(best_overlap, overlap)

        if best_overlap >= 0.6:
            return 1.0
        if best_overlap >= 0.3:
            return 0.5
        return 0.0

    @staticmethod
    def _build_vacancy_text(vacancy: dict) -> str:
        title = vacancy.get("title", "")
        description = vacancy.get("description", "")
        skills = " ".join(vacancy.get("skills", []))
        position = vacancy.get("position", "")
        return f"{title}. {position}. {description}. {skills}".strip()

    @staticmethod
    def _semantic_scores(resume_text: str, vacancies: list[dict]) -> list[float]:
        """Косинусное сходство BERT-эмбеддингов резюме и каждой вакансии."""
        if not resume_text.strip() or not vacancies:
            return [0.0 for _ in vacancies]

        vacancy_texts = [MatchingService._build_vacancy_text(v) for v in vacancies]
        return EmbeddingService.cosine_similarities(resume_text, vacancy_texts)

    @staticmethod
    def rank_vacancies(
        resume_text: str,
        resume_skills: list[str],
        resume_positions: list[str],
        resume_level: str,
        vacancies: list[dict],
    ) -> list[dict]:
        ranked = []
        semantic_scores = MatchingService._semantic_scores(resume_text, vacancies)

        resume_skill_set = set(resume_skills)
        resume_position_set = set(resume_positions)

        for idx, vacancy in enumerate(vacancies):
            vacancy_skills = vacancy.get("skills", [])
            vacancy_skill_set = set(vacancy_skills)

            matched_skills = sorted(list(resume_skill_set & vacancy_skill_set))
            missing_skills = sorted(list(vacancy_skill_set - resume_skill_set))

            skill_score = (
                len(matched_skills) / len(vacancy_skills) if vacancy_skills else 0.0
            )

            position_score = MatchingService._position_score(
                vacancy.get("position", ""),
                resume_position_set,
            )
            normalized_resume_level = MatchingService._normalize_level(resume_level)
            normalized_vacancy_level = MatchingService._normalize_level(
                vacancy.get("level", "")
            )
            level_score = (
                1.0 if normalized_vacancy_level == normalized_resume_level else 0.0
            )
            semantic_score = semantic_scores[idx]

            # Hybrid ranking: learned weights (if available) or hardcoded defaults.
            w = _load_learned_weights() or [0.55, 0.30, 0.10, 0.05]
            final_score = (
                (semantic_score * w[0])
                + (skill_score * w[1])
                + (position_score * w[2])
                + (level_score * w[3])
            )
            relevance = round(final_score * 100, 2)

            ranked.append(
                {
                    "id": vacancy.get("id"),
                    "title": vacancy.get("title"),
                    "company": vacancy.get("company"),
                    "source": vacancy.get("source", "Unknown"),
                    "position": vacancy.get("position"),
                    "level": vacancy.get("level"),
                    "description": vacancy.get("description"),
                    "url": vacancy.get("url"),
                    "skills": vacancy_skills,
                    "matched_skills": matched_skills,
                    "missing_skills": missing_skills,
                    "score_breakdown": {
                        "semantic": round(semantic_score * 100, 2),
                        "skills": round(skill_score * 100, 2),
                        "position": round(position_score * 100, 2),
                        "level": round(level_score * 100, 2),
                    },
                    "relevance": relevance,
                }
            )

        ranked.sort(key=lambda item: item["relevance"], reverse=True)
        return ranked