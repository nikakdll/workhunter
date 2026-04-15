from fastapi import APIRouter, File, HTTPException, UploadFile
from app.services.file_parser import FileParserService
from app.ml.resume_analyzer import ResumeAnalyzer
from app.ml.role_classifier import RoleClassifier
from app.services.vacancy_service import VacancyService
from app.services.matching_service import MatchingService
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/resume", tags=["Resume"])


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
    )

    vacancies_result = VacancyService.load_vacancies_with_meta(
        resume_skills=resume_skills,
        resume_positions=resume_positions,
        city=resume_city,
        desired_position_raw=desired_position_raw,
        limit=30,
    )
    vacancies = vacancies_result["vacancies"]
    ranked_vacancies = MatchingService.rank_vacancies(
        resume_text=extracted_text,
        resume_skills=resume_skills,
        resume_positions=resume_positions,
        resume_level=resume_level,
        vacancies=vacancies,
    )

    recommendations = RecommendationService.get_missing_skills_recommendations(
        ranked_vacancies, top_n=5
    )

    return {
        "filename": file.filename,
        "analysis": analysis,
        "detected_roles": detected_roles,
        "vacancies": ranked_vacancies[:12],
        "recommendations": recommendations[:10],
        "vacancies_provider": vacancies_result["provider"],
        "fallback_reason": vacancies_result["fallback_reason"],
    }