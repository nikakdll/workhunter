from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from app.ml.skill_matcher import SkillMatcher
from app.services.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

_WEIGHTS_PATH = Path(__file__).resolve().parents[2] / "models" / "ranker_weights.json"

# Семантика: короткий профиль кандидата и усечённое описание вакансии (меньше шума, чем полный текст).
_SEMANTIC_PROFILE_MAX = 2500
_SEMANTIC_VACANCY_DESC_MAX = 1200
_EXPERIENCE_SNIPPET_MAX = 700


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
        if "junior" in value or "джун" in value:
            return "Junior"
        if "middle" in value or "мидл" in value:
            return "Middle"
        if "senior" in value or "сеньор" in value or "синьор" in value:
            return "Senior"
        # Типичные формулировки из API (без ложных срабатываний «1» в «10 лет»)
        if re.search(r"\b10\b", value) and ("лет" in value or "years" in value or "год" in value):
            return "Senior"
        if re.search(r"более\s*6|от\s*6\s*(?:лет|years)", value):
            return "Senior"
        if re.search(r"от\s*3\s*(?:до\s*)?6|3\s*[-–]\s*6", value):
            return "Middle"
        if re.search(
            r"1\s*(?:год|лет|года).{0,22}3\s*(?:год|лет|года)|"
            r"от\s*1\s*(?:до\s*)?3|1\s*[-–]\s*3",
            value,
        ):
            return "Junior"
        if re.search(r"3\s*(?:год|лет|года).{0,22}6\s*(?:год|лет|года)", value):
            return "Middle"
        if re.search(r"(?:^|[^\d])1(?:[^\d]|$)", value) and (
            "год" in value or "лет" in value or "years" in value
        ):
            return "Junior"
        if "6" in value and ("лет" in value or "years" in value):
            return "Senior"
        return "Unknown"

    @staticmethod
    def _max_vacancy_rank_for_resume(resume_norm: str) -> int | None:
        """
        Верхняя граница уровня вакансии для кандидата (ранг: Middle=2, Senior=3).
        Intern/Junior — не показываем Senior (максимум Middle).
        """
        if resume_norm == "Unknown":
            return None
        if resume_norm in ("Intern", "Junior"):
            return 2
        if resume_norm in ("Middle", "Senior"):
            return 3
        return None

    @staticmethod
    def _infer_level_from_title(title: str) -> str:
        t = (title or "").lower()
        if re.search(r"\bintern\b|стаж[её]р", t):
            return "Intern"
        if re.search(r"\bjunior\b|джуниор|джун\b|\bjr\.?\b", t):
            return "Junior"
        if re.search(r"\bmiddle\b|мидл|\bmid\b", t):
            return "Middle"
        if re.search(
            r"\bsenior\b|сеньор|синьор|\bsr\.?\b|team\s*lead|тимлид|tech\s*lead|"
            r"lead\s+developer|principal|старший\s+(?:разработчик|инженер)",
            t,
        ):
            return "Senior"
        return "Unknown"

    @staticmethod
    def _effective_vacancy_level(vacancy: dict) -> str:
        from_field = MatchingService._normalize_level(vacancy.get("level", ""))
        if from_field != "Unknown":
            return from_field
        return MatchingService._infer_level_from_title(
            f'{vacancy.get("title") or ""} {vacancy.get("position") or ""}'
        )

    _LEVEL_RANK = {"Intern": 0, "Junior": 1, "Middle": 2, "Senior": 3, "Unknown": -1}

    @staticmethod
    def _level_match_score(resume_norm: str, vacancy_norm: str) -> float:
        """
        Мягкое сходство уровня: 1.0 — совпадение; 0.5/0.25 — соседние ступени;
        при Unknown с любой стороны — 0.5 (не штрафуем).
        """
        if resume_norm == "Unknown" or vacancy_norm == "Unknown":
            return 0.5
        r = MatchingService._LEVEL_RANK.get(resume_norm, -1)
        v = MatchingService._LEVEL_RANK.get(vacancy_norm, -1)
        if r < 0 or v < 0:
            return 0.5
        d = abs(v - r)
        if d == 0:
            return 1.0
        if d == 1:
            return 0.5
        if d == 2:
            return 0.25
        return 0.0

    @staticmethod
    def _resume_level_norm_for_filter(
        resume_level: str, experience_years: int | None = None
    ) -> str:
        """Уровень кандидата для отсечения вакансий: строка + фолбэк по годам опыта."""
        norm = MatchingService._normalize_level(resume_level)
        if norm != "Unknown":
            return norm
        if experience_years is None:
            return "Unknown"
        if experience_years == 0:
            return "Intern"
        if experience_years < 2:
            return "Junior"
        if experience_years < 5:
            return "Middle"
        return "Senior"

    @staticmethod
    def vacancy_fits_resume_level(
        vacancy: dict,
        resume_level: str,
        experience_years: int | None = None,
    ) -> bool:
        """False, если вакансия явно Senior, а у кандидата Intern/Junior (и т.п.)."""
        resume_norm = MatchingService._resume_level_norm_for_filter(
            resume_level, experience_years
        )
        max_r = MatchingService._max_vacancy_rank_for_resume(resume_norm)
        if max_r is None:
            return True
        vac_norm = MatchingService._effective_vacancy_level(vacancy)
        if vac_norm == "Unknown":
            return True
        v_rank = MatchingService._LEVEL_RANK.get(vac_norm, -1)
        if v_rank < 0:
            return True
        return v_rank <= max_r


    @staticmethod
    def _allowed_vacancy_levels_for_market(resume_norm: str) -> set[str] | None:
        """
        Допустимые уровни вакансий для рыночного анализа навыков.
        Junior — без Senior; Middle — включая Senior; и т.д.
        Unknown в резюме — без ограничения.
        """
        if resume_norm == "Unknown":
            return None
        if resume_norm == "Intern":
            return {"Intern", "Junior", "Unknown"}
        if resume_norm == "Junior":
            return {"Intern", "Junior", "Middle", "Unknown"}
        if resume_norm == "Middle":
            return {"Junior", "Middle", "Senior", "Unknown"}
        if resume_norm == "Senior":
            return {"Middle", "Senior", "Unknown"}
        return None

    @staticmethod
    def _level_fit_distance(resume_norm: str, vacancy_norm: str) -> int:
        """Меньше — ближе по уровню (вторичный приоритет после заголовка)."""
        r = MatchingService._LEVEL_RANK.get(resume_norm, -1)
        v = MatchingService._LEVEL_RANK.get(vacancy_norm, -1)
        if r < 0 or v < 0:
            return 9
        return abs(v - r)

    @staticmethod
    def prioritize_market_vacancies_for_analysis(
        ranked: list[dict],
        profession_query: str,
        resume_level: str,
        experience_years: int | None = None,
    ) -> list[dict]:
        """
        Упорядочивает вакансии для агрегации «что изучить»:
        1) сходство названия вакансии с запросом профессии;
        2) соответствие уровня (Junior без Senior и т.д.);
        3) итоговая релевантность из rank_vacancies.
        """
        if not ranked:
            return []
        pq = (profession_query or "").strip() or "разработчик"
        resume_norm = MatchingService._resume_level_norm_for_filter(
            resume_level, experience_years
        )
        allowed = MatchingService._allowed_vacancy_levels_for_market(resume_norm)

        titles = [
            (v.get("title") or v.get("position") or "").strip()
            for v in ranked
        ]
        title_sims = EmbeddingService.cosine_similarities(pq, titles)

        scored: list[tuple[dict, float, int, float]] = []
        for v, ts in zip(ranked, title_sims):
            vac_norm = MatchingService._normalize_level(v.get("level", ""))
            if allowed is not None and vac_norm not in allowed:
                continue
            dist = MatchingService._level_fit_distance(resume_norm, vac_norm)
            rel = float(v.get("relevance") or 0)
            scored.append((v, float(ts), dist, rel))

        if not scored:
            for v, ts in zip(ranked, title_sims):
                rel = float(v.get("relevance") or 0)
                vac_norm = MatchingService._normalize_level(v.get("level", ""))
                dist = MatchingService._level_fit_distance(resume_norm, vac_norm)
                scored.append((v, float(ts), dist, rel))

        scored.sort(key=lambda x: (-x[1], x[2], -x[3]))
        return [t[0] for t in scored]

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
    def build_semantic_profile_resume(
        full_text: str,
        skills: list[str],
        positions: list[str],
        desired_position_raw: str | None = None,
        summary: str | None = None,
    ) -> str:
        """
        Короткая строка для семантического сравнения с вакансией: желаемая роль,
        роли из опыта, стек, затем summary или фрагмент текста резюме.
        """
        parts: list[str] = []
        d = (desired_position_raw or "").strip()
        if d:
            parts.append(d)
        if positions:
            parts.append(", ".join(positions[:5]))
        if skills:
            parts.append(", ".join(skills[:25]))
        if summary and summary.strip():
            parts.append(summary.strip())
        else:
            ft = (full_text or "").strip()
            if ft:
                if len(ft) > _EXPERIENCE_SNIPPET_MAX:
                    parts.append(ft[:_EXPERIENCE_SNIPPET_MAX] + "…")
                else:
                    parts.append(ft)
        text = ". ".join(p for p in parts if p).strip()
        if len(text) > _SEMANTIC_PROFILE_MAX:
            text = text[:_SEMANTIC_PROFILE_MAX] + "…"
        return text

    @staticmethod
    def build_semantic_vacancy_text(vacancy: dict) -> str:
        """Заголовок, должность, усечённое описание и навыки — для эмбеддингов."""
        title = (vacancy.get("title") or "").strip()
        position = (vacancy.get("position") or "").strip()
        desc = (vacancy.get("description") or "").strip()
        if len(desc) > _SEMANTIC_VACANCY_DESC_MAX:
            desc = desc[:_SEMANTIC_VACANCY_DESC_MAX] + "…"
        skills = " ".join(vacancy.get("skills") or [])
        return f"{title}. {position}. {desc}. {skills}".strip()

    @staticmethod
    def _build_vacancy_text(vacancy: dict) -> str:
        """Совместимость с тестами; для ранжирования используется build_semantic_vacancy_text."""
        return MatchingService.build_semantic_vacancy_text(vacancy)

    @staticmethod
    def _semantic_scores(resume_semantic: str, vacancies: list[dict]) -> list[float]:
        """Косинусное сходство эмбеддингов короткого профиля резюме и каждой вакансии."""
        if not (resume_semantic or "").strip() or not vacancies:
            return [0.0 for _ in vacancies]

        vacancy_texts = [MatchingService.build_semantic_vacancy_text(v) for v in vacancies]
        return EmbeddingService.cosine_similarities(resume_semantic, vacancy_texts)

    @staticmethod
    def _city_score(vacancy: dict, resume_city: str | None) -> float:
        """Бонус за совпадение города: 1.0 — совпал, 0.5 — удалёнка, 0.0 — другой."""
        if not resume_city:
            return 0.5
        vacancy_city = (vacancy.get("vacancy_city") or "").lower()
        is_remote = vacancy.get("is_remote", False)
        resume_city_lower = resume_city.lower()

        if resume_city_lower in vacancy_city or vacancy_city in resume_city_lower:
            return 1.0
        if is_remote:
            return 0.5
        return 0.0

    @staticmethod
    def rank_vacancies(
        resume_text: str,
        resume_skills: list[str],
        resume_positions: list[str],
        resume_level: str,
        vacancies: list[dict],
        resume_city: str | None = None,
        resume_semantic_profile: str | None = None,
        desired_position_raw: str | None = None,
        resume_summary: str | None = None,
        experience_years: int | None = None,
    ) -> list[dict]:
        ranked = []
        profile = (resume_semantic_profile or "").strip()
        if not profile:
            profile = MatchingService.build_semantic_profile_resume(
                full_text=resume_text,
                skills=resume_skills,
                positions=resume_positions,
                desired_position_raw=desired_position_raw,
                summary=resume_summary,
            )
        semantic_scores = MatchingService._semantic_scores(profile, vacancies)
        resume_position_set = set(resume_positions)
        normalized_resume_level = MatchingService._resume_level_norm_for_filter(
            resume_level, experience_years=experience_years
        )
        w = _load_learned_weights() or [0.45, 0.25, 0.10, 0.05, 0.15]

        for idx, vacancy in enumerate(vacancies):
            vacancy_skills = vacancy.get("skills", [])

            matched_skills, missing_skills, skill_score = SkillMatcher.match(
                resume_skills,
                vacancy_skills,
                vacancy_title=vacancy.get("title") or vacancy.get("position"),
            )

            position_score = MatchingService._position_score(
                vacancy.get("position", ""),
                resume_position_set,
            )
            vacancy_level = MatchingService._effective_vacancy_level(vacancy)
            level_score = MatchingService._level_match_score(
                normalized_resume_level, vacancy_level
            )
            semantic_score = semantic_scores[idx]
            city_score = MatchingService._city_score(vacancy, resume_city)

            if len(w) >= 5:
                final_score = (
                    (semantic_score * w[0])
                    + (skill_score * w[1])
                    + (position_score * w[2])
                    + (level_score * w[3])
                    + (city_score * w[4])
                )
            else:
                final_score = (
                    (semantic_score * w[0])
                    + (skill_score * w[1])
                    + (position_score * w[2])
                    + (level_score * w[3])
                )
            relevance = round(final_score * 100, 2)

            if city_score >= 1.0:
                city_priority = 0
            elif city_score >= 0.5:
                city_priority = 1
            else:
                city_priority = 2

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
                    "vacancy_city": vacancy.get("vacancy_city") or "",
                    "is_remote": bool(vacancy.get("is_remote", False)),
                    "skills": vacancy_skills,
                    "matched_skills": matched_skills,
                    "missing_skills": missing_skills,
                    "score_breakdown": {
                        "semantic": round(semantic_score * 100, 2),
                        "skills": round(skill_score * 100, 2),
                        "position": round(position_score * 100, 2),
                        "level": round(level_score * 100, 2),
                        "city": round(city_score * 100, 2),
                    },
                    "relevance": relevance,
                    "_city_priority": city_priority,
                }
            )
            if idx < 3 and logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    "rank_vacancy idx=%d vac_id=%s relevance=%.2f "
                    "semantic=%.1f%% skills=%.1f%% position=%.1f%% level=%.1f%% city=%.1f%%",
                    idx,
                    vacancy.get("id"),
                    float(relevance),
                    semantic_score * 100,
                    skill_score * 100,
                    position_score * 100,
                    level_score * 100,
                    city_score * 100,
                )

        ranked.sort(key=lambda item: (item["_city_priority"], -item["relevance"]))
        for item in ranked:
            item.pop("_city_priority", None)
        return ranked