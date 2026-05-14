from fastapi import APIRouter, File, HTTPException, UploadFile
from app.services.file_parser import FileParserService
from app.ml.resume_analyzer import ResumeAnalyzer
from app.ml.role_classifier import RoleClassifier
from app.services.vacancy_service import VacancyService
from app.services.matching_service import MatchingService
from app.services.recommendation_service import RecommendationService
from app.services.embedding_service import EmbeddingService

router = APIRouter(prefix="/resume", tags=["Resume"])

# Минимальный итоговый процент релевантности для показа пользователю
MIN_RELEVANCE_PCT = 30.0

# Широкая выборка по профессии — только для «что изучить» (список вакансий на экране не меняется)
MARKET_FETCH_LIMIT = 50
MARKET_REC_TOP_VACANCIES = 25


def resolve_profession_query(
    desired_position_raw: str | None,
    detected_roles: list,
    resume_positions: list[str],
) -> tuple[str, str]:
    """
    Широкий запрос по профессии для рыночной выдачи.
    Приоритет: явная желаемая должность > ML-роль > первая позиция из опыта > default.
    Второй элемент — тег для UI/логов: desired_position | ml_role | resume_position | default.
    """
    d = (desired_position_raw or "").strip()
    if d:
        return d, "desired_position"
    if detected_roles:
        q = (detected_roles[0].get("search_query") or "").strip()
        if q:
            return q, "ml_role"
    if resume_positions:
        p = (str(resume_positions[0]) or "").strip()
        if p:
            return p, "resume_position"
    return "разработчик", "default"


@router.post("/upload")
async def upload_resume(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не выбран")

    content = await file.read()

    try:
        extracted_text = FileParserService.parse_file(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "filename": file.filename,
        "content_type": file.content_type,
        "size": len(content),
        "text_preview": extracted_text[:3000],
    }


@router.post("/analyze")
async def analyze_resume(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не выбран")

    content = await file.read()

    try:
        extracted_text = FileParserService.parse_file(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    analysis = ResumeAnalyzer.analyze(extracted_text)

    return {
        "filename": file.filename,
        "text_preview": extracted_text[:3000],
        "analysis": analysis,
        "embedding_backend": EmbeddingService.backend_name(),
    }


@router.post("/match")
async def match_resume(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не выбран")

    content = await file.read()

    try:
        extracted_text = FileParserService.parse_file(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    analysis = ResumeAnalyzer.analyze(extracted_text)

    resume_skills = analysis.get("skills", [])
    resume_positions = analysis.get("positions", [])
    resume_level = analysis.get("level", "Нет данных")
    resume_city = analysis.get("city")
    desired_position_raw = analysis.get("desired_position_raw")

    # ML-определение роли для отображения и для дополнения ответа
    detected_roles = RoleClassifier.classify(
        desired_position_raw=desired_position_raw,
        skills=resume_skills,
        positions=resume_positions,
        top_k=3,
        resume_text=extracted_text,
    )

    vacancies_result = VacancyService.load_vacancies_with_meta(
        resume_skills=resume_skills,
        resume_positions=resume_positions,
        city=resume_city,
        desired_position_raw=desired_position_raw,
        limit=20,
        resume_text=extracted_text,
        level=resume_level,
    )
    experience_years = analysis.get("experience_years")
    vacancies = [
        v
        for v in vacancies_result["vacancies"]
        if MatchingService.vacancy_fits_resume_level(
            v, resume_level, experience_years=experience_years
        )
    ]
    ranked_vacancies = MatchingService.rank_vacancies(
        resume_text=extracted_text,
        resume_skills=resume_skills,
        resume_positions=resume_positions,
        resume_level=resume_level,
        vacancies=vacancies,
        resume_city=resume_city,
        desired_position_raw=desired_position_raw,
        resume_summary=analysis.get("summary"),
        experience_years=experience_years,
    )
    ranked_vacancies = [
        v
        for v in ranked_vacancies
        if float(v.get("relevance") or 0) >= MIN_RELEVANCE_PCT
    ]

    profession_query, profession_query_source = resolve_profession_query(
        desired_position_raw, detected_roles, resume_positions
    )

    market_result = VacancyService.load_vacancies_profession_broad_with_meta(
        profession_query=profession_query,
        limit=MARKET_FETCH_LIMIT,
    )
    market_vacancies = [
        v
        for v in market_result["vacancies"]
        if MatchingService.vacancy_fits_resume_level(
            v, resume_level, experience_years=experience_years
        )
    ]
    market_ranked: list = []
    if market_vacancies:
        market_ranked = MatchingService.rank_vacancies(
            resume_text=extracted_text,
            resume_skills=resume_skills,
            resume_positions=resume_positions,
            resume_level=resume_level,
            vacancies=market_vacancies,
            resume_city=None,
            desired_position_raw=desired_position_raw,
            resume_summary=analysis.get("summary"),
            experience_years=experience_years,
        )
        market_ranked = MatchingService.prioritize_market_vacancies_for_analysis(
            market_ranked,
            profession_query=profession_query,
            resume_level=resume_level,
            experience_years=experience_years,
        )

    rec_top = min(MARKET_REC_TOP_VACANCIES, len(market_ranked)) or 5
    recommendations = RecommendationService.get_missing_skills_recommendations(
        market_ranked, top_n=rec_top
    )
    recommendations_source = "profession_market"
    if not recommendations and ranked_vacancies:
        recommendations = RecommendationService.get_missing_skills_recommendations(
            ranked_vacancies, top_n=5
        )
        recommendations_source = "displayed_vacancies"

    final_vacancies = _balanced_vacancies(ranked_vacancies, target=18)
    # _balanced_vacancies чередует источники — для UI сортируем по итоговому % (убыв.)
    final_vacancies.sort(key=lambda v: -float(v.get("relevance") or 0))

    return {
        "filename": file.filename,
        "analysis": analysis,
        "detected_roles": detected_roles,
        "profession_query": profession_query,
        "profession_query_source": profession_query_source,
        "role_classification_note": (
            "detected_roles — вспомогательный список (ML). "
            "Поиск вакансий для «что изучить» использует profession_query "
            "с приоритетом: желаемая должность → ML-роль → позиция из опыта."
        ),
        "vacancies": final_vacancies,
        "recommendations": recommendations[:10],
        "recommendations_context": {
            "profession_query": profession_query,
            "profession_query_source": profession_query_source,
            "vacancies_analyzed": len(market_ranked),
            "source": recommendations_source,
            "market_fetch_provider": market_result.get("provider"),
            "market_fetch_fallback_reason": market_result.get("fallback_reason"),
        },
        "vacancies_provider": vacancies_result["provider"],
        "fallback_reason": vacancies_result["fallback_reason"],
        "embedding_backend": EmbeddingService.backend_name(),
    }


_KNOWN_SOURCES = ("HeadHunter", "Trudvsem", "Habr Career", "Rabota.ru")


def _balanced_vacancies(ranked: list, target: int = 18) -> list:
    """
    Возвращает target вакансий, стараясь взять поровну из каждого источника.
    Порядок внутри источника сохраняется (по убыванию релевантности).
    Если одного источника не хватает — добирает из других.
    """
    buckets: dict[str, list] = {src: [] for src in _KNOWN_SOURCES}
    other: list = []
    for v in ranked:
        src = v.get("source", "")
        if src in buckets:
            buckets[src].append(v)
        else:
            other.append(v)

    active = {src: lst for src, lst in buckets.items() if lst}
    n_sources = len(active) or 1
    per_source = target // n_sources

    taken: dict[str, int] = {}
    for src, lst in active.items():
        taken[src] = min(per_source, len(lst))

    remaining = target - sum(taken.values())
    for src, lst in active.items():
        if remaining <= 0:
            break
        extra = min(remaining, len(lst) - taken[src])
        taken[src] += extra
        remaining -= extra
    if remaining > 0:
        taken["_other"] = min(remaining, len(other))

    parts = {src: active[src][: taken.get(src, 0)] for src in active}
    other_part = other[: taken.get("_other", 0)]

    interleaved: list = []
    max_len = max((len(p) for p in parts.values()), default=0)
    source_order = [s for s in _KNOWN_SOURCES if s in parts]
    for i in range(max_len):
        for src in source_order:
            if i < len(parts[src]):
                interleaved.append(parts[src][i])
    interleaved.extend(other_part)

    return interleaved[:target]