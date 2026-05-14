"""
SkillMatcher — ML-сопоставление навыков через SBERT-эмбеддинги.

Вместо жёсткого set intersection по словарю, сравнивает навыки
через cosine similarity эмбеддингов. Это позволяет:
  - "Next.js" ≈ "NextJS" (разные написания)
  - "UI/UX" ≈ "UX-дизайн" (семантическая близость)
  - "Vite" ≈ "Vite.js" (без записи в словаре)

Словарный matching сохраняется как fallback.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache

import numpy as np

logger = logging.getLogger(__name__)

# Калибровка: P@1 по синтетике; 0.78 — баланс «синоним/опечатка» vs «Git vs GitLab».
_SIMILARITY_THRESHOLD = 0.78
# Нижняя планка для слабых эмбеддингов при частичном совпадении строк (см. цикл в match).
_EXACT_BOOST_THRESHOLD = 0.60
# Порог, если одна нормализованная строка — подстрока другой (не короче 4 симв., иначе Git~GitLab).
_SUBSTRING_MATCH_FLOOR = 0.80
_MIN_SUBSTR_FOR_FLOOR = 4

_TOKEN_SPLIT = re.compile(r"[,;\n\r|•·▪●►–—]+")
_WHITESPACE_CLEANUP = re.compile(r"\s{2,}")
_NOISE_WORDS = frozenset({
    "и", "или", "в", "с", "со", "на", "по", "от", "до", "для", "из", "к", "о", "у",
    "при", "как", "так", "что", "это", "все", "под", "без", "за", "над", "про",
    "навыки", "skills", "технологии", "стек", "знания", "опыт",
    "also", "and", "or", "with", "for", "the", "etc", "using",
})

_MIN_SKILL_LEN = 2
_MAX_SKILL_LEN = 40


_LOOKS_LIKE_TECH = re.compile(
    r"^[A-Za-zА-Яа-яёЁ][A-Za-zА-Яа-яёЁ0-9.#+\-_/]{0,38}$"
)
_COMPOUND_SKILLS = frozenset({
    "rest api", "ci cd", "ci/cd", "machine learning", "deep learning",
    "unit test", "unit tests", "design patterns",
})


def _is_valid_token(t: str) -> bool:
    t = t.strip(".-–—:() \t\n\r")
    if not t or len(t) < _MIN_SKILL_LEN or len(t) > _MAX_SKILL_LEN:
        return False
    if t.lower() in _NOISE_WORDS:
        return False
    if t[0].isdigit() and not any(c.isalpha() for c in t):
        return False
    return True


def extract_raw_skills(text: str) -> list[str]:
    """
    Извлекает «сырые» навыки из текста — разбивает по разделителям
    (запятые, переводы строк, точки с запятой) и отфильтровывает шум.

    Если чанк содержит несколько слов, каждое из которых выглядит как
    технология (SQL CSS → SQL, CSS), разбивает по пробелу.
    """
    tokens: list[str] = []
    for chunk in _TOKEN_SPLIT.split(text):
        chunk = _WHITESPACE_CLEANUP.sub(" ", chunk).strip()
        chunk = chunk.strip(".-–—:() \t\n\r")
        if not chunk:
            continue

        if chunk.lower() in _COMPOUND_SKILLS:
            tokens.append(chunk)
            continue
        words = chunk.split()
        if len(words) >= 2 and all(_LOOKS_LIKE_TECH.match(w) for w in words):
            for w in words:
                w = w.strip(".-–—:() ")
                if _is_valid_token(w):
                    tokens.append(w)
        else:
            if _is_valid_token(chunk):
                tokens.append(chunk)
    return tokens


def _normalize_for_exact(s: str) -> str:
    return re.sub(r"[\s\-_./]+", "", s).lower()


_SKILL_MERGE_THRESHOLD = 0.86


def _embedding_merge_ok(shorter: str, longer: str) -> bool:
    """
    Не объединять разные сущности вроде «Git» и «GitLab» (высокая косинусная
    близость из‑за общего префикса), если короткая строка — подстрока длинной.
    """
    a, b = shorter.strip().lower(), longer.strip().lower()
    if len(a) < 3 or len(b) < 3:
        return True
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    if short != long and short in long and max(len(a), len(b)) <= 10:
        return False
    return True


def _embedding_similarity_pair_allowed(resume_s: str, vacancy_s: str) -> bool:
    """Не опираться на cos-sim для пар вроде Git↔GitLab (короткий префикс-подстрока)."""
    rnorm = _normalize_for_exact(resume_s)
    vnorm = _normalize_for_exact(vacancy_s)
    if rnorm == vnorm:
        return True
    if rnorm in vnorm or vnorm in rnorm:
        return min(len(rnorm), len(vnorm)) >= _MIN_SUBSTR_FOR_FLOOR
    return True


def normalize_skill_tokens(
    tokens: list[str],
    merge_threshold: float = _SKILL_MERGE_THRESHOLD,
) -> list[str]:
    """
    Нормализует список «сырых» навыков без словаря:
    1. Точная дедупликация по нормализованной строке.
    2. Объединение близких вариантов через cosine similarity SBERT
       (например «react.js» и «React»), представитель — более длинный токен.
    При недоступности SBERT — только сортировка уникальных токенов.
    """
    if not tokens:
        return []

    unique: list[str] = []
    seen: set[str] = set()
    for t in tokens:
        t = t.strip()
        if not t:
            continue
        key = _normalize_for_exact(t)
        if key in seen:
            continue
        seen.add(key)
        unique.append(t)

    try:
        from app.services.embedding_service import EmbeddingService
        from app.services.embedding_service import _try_load_bert

        if _try_load_bert() is None:
            return sorted(unique, key=str.lower)

        vecs = EmbeddingService.encode(unique)
        order = sorted(range(len(unique)), key=lambda i: len(unique[i]), reverse=True)
        reps: list[int] = []
        for i in order:
            vec = vecs[i]
            merged_into = False
            for ri in reps:
                sim = float(np.dot(vec, vecs[ri]))
                if sim < merge_threshold:
                    continue
                a, b = unique[i], unique[ri]
                short, long = (a, b) if len(a) <= len(b) else (b, a)
                if not _embedding_merge_ok(short, long):
                    continue
                merged_into = True
                break
            if not merged_into:
                reps.append(i)
        return sorted([unique[i] for i in reps], key=str.lower)
    except Exception as exc:
        logger.warning("normalize_skill_tokens: %s", exc)
        return sorted(unique, key=str.lower)


@lru_cache(maxsize=64)
def _encode_skills(skills_tuple: tuple[str, ...]) -> np.ndarray:
    """Кэширует эмбеддинги набора навыков (tuple для hashability)."""
    from app.services.embedding_service import EmbeddingService
    return EmbeddingService.encode(list(skills_tuple))


class SkillMatcher:
    """
    ML-сопоставление навыков резюме и вакансии.

    Алгоритм:
    1. Точное совпадение (нормализованное): "React.js" == "react.js"
    2. SBERT cosine similarity: "Next.js" ≈ "NextJS" (>= threshold)
    3. Словарный fallback если SBERT недоступен
    """

    @staticmethod
    def match(
        resume_skills: list[str],
        vacancy_skills: list[str],
        threshold: float = _SIMILARITY_THRESHOLD,
        vacancy_title: str | None = None,
    ) -> tuple[list[str], list[str], float]:
        """
        Возвращает (matched_skills, missing_skills, skill_score).

        matched_skills — навыки вакансии, найденные в резюме (ML + exact).
        missing_skills — навыки вакансии, НЕ найденные в резюме.
        skill_score    — доля совпавших навыков [0..1].
        """
        from app.ml.vacancy_skills import (
            filter_vacancy_skill_for_match,
            is_title_echo_skill,
        )

        vacancy_skills = [s for s in vacancy_skills if filter_vacancy_skill_for_match(s)]
        if not vacancy_skills:
            return [], [], 0.0
        if not resume_skills:
            return [], sorted(vacancy_skills), 0.0

        matched: set[str] = set()
        resume_norm = {_normalize_for_exact(s): s for s in resume_skills}

        # Фаза 1: точное нормализованное совпадение
        for vskill in vacancy_skills:
            vnorm = _normalize_for_exact(vskill)
            if vnorm in resume_norm:
                matched.add(vskill)

        unmatched_vacancy = [s for s in vacancy_skills if s not in matched]
        if not unmatched_vacancy:
            score = len(matched) / len(vacancy_skills)
            return sorted(matched), [], score

        # Фаза 1.5: вложенные написания без BERT (Postgres ⊂ PostgreSQL)
        for vskill in list(unmatched_vacancy):
            vnorm = _normalize_for_exact(vskill)
            for rskill in resume_skills:
                rnorm = _normalize_for_exact(rskill)
                if vnorm == rnorm:
                    continue
                if vnorm in rnorm or rnorm in vnorm:
                    if min(len(vnorm), len(rnorm)) >= _MIN_SUBSTR_FOR_FLOOR:
                        matched.add(vskill)
                        break

        unmatched_vacancy = [s for s in vacancy_skills if s not in matched]
        if not unmatched_vacancy:
            score = len(matched) / len(vacancy_skills)
            return sorted(matched), [], score

        # Фаза 2: SBERT / TF-IDF cosine similarity
        try:
            from app.services.embedding_service import EmbeddingService
            from app.services.embedding_service import _try_load_bert

            if _try_load_bert() is not None:
                r_tuple = tuple(resume_skills)
                v_tuple = tuple(unmatched_vacancy)

                r_vecs = _encode_skills(r_tuple)
                v_vecs = _encode_skills(v_tuple)

                sim_matrix = v_vecs @ r_vecs.T  # (V x R)

                for vi, vskill in enumerate(unmatched_vacancy):
                    row = sim_matrix[vi]
                    best_sim = 0.0
                    for ri, rskill in enumerate(resume_skills):
                        if not _embedding_similarity_pair_allowed(rskill, vskill):
                            continue
                        best_sim = max(best_sim, float(row[ri]))

                    vnorm = _normalize_for_exact(vskill)

                    # Бонус за вложенное написание (Postgres/PostgreSQL), без коротких префиксов.
                    for rskill in resume_skills:
                        if not _embedding_similarity_pair_allowed(rskill, vskill):
                            continue
                        rnorm = _normalize_for_exact(rskill)
                        if vnorm == rnorm:
                            continue
                        if vnorm in rnorm or rnorm in vnorm:
                            if min(len(vnorm), len(rnorm)) >= _MIN_SUBSTR_FOR_FLOOR:
                                best_sim = max(best_sim, _SUBSTRING_MATCH_FLOOR)
                            else:
                                best_sim = max(
                                    best_sim,
                                    _EXACT_BOOST_THRESHOLD + 0.12,
                                )

                    if best_sim >= threshold:
                        matched.add(vskill)
        except Exception as exc:
            logger.warning("Skill embedding matching failed: %s", exc)

        matched_list = sorted(matched)
        missing_list = sorted(
            s
            for s in vacancy_skills
            if s not in matched and not is_title_echo_skill(s, vacancy_title)
        )
        score = len(matched_list) / len(vacancy_skills) if vacancy_skills else 0.0

        return matched_list, missing_list, score
