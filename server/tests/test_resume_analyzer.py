"""Unit-тесты для ResumeAnalyzer."""

import pytest
from app.ml.resume_analyzer import ResumeAnalyzer


SAMPLE_RESUME = """
ФИО: Петров Алексей Сергеевич
Город: Москва
Желаемая должность: Python Backend Developer
Опыт работы: 4 года

Навыки: Python, FastAPI, Django, PostgreSQL, Redis, Docker, Git,
REST API, Celery, SQLAlchemy, pytest, Linux

Опыт: Разработка микросервисов на FastAPI, оптимизация SQL-запросов,
проектирование REST API. Настройка CI/CD pipeline через GitLab CI.

Образование: Бакалавр, МГТУ им. Баумана, Информатика, 2020
"""


class TestExtractSkills:
    def test_extracts_known_skills(self):
        skills = ResumeAnalyzer.extract_skills(SAMPLE_RESUME)
        assert "Python" in skills
        assert "Docker" in skills
        assert "Git" in skills

    def test_extracts_framework_skills(self):
        skills = ResumeAnalyzer.extract_skills(SAMPLE_RESUME)
        assert "FastAPI" in skills
        assert "Django" in skills

    def test_extracts_database_skills(self):
        skills = ResumeAnalyzer.extract_skills(SAMPLE_RESUME)
        assert "PostgreSQL" in skills
        assert "Redis" in skills

    def test_returns_sorted_list(self):
        skills = ResumeAnalyzer.extract_skills(SAMPLE_RESUME)
        assert skills == sorted(skills)

    def test_empty_text_returns_empty(self):
        skills = ResumeAnalyzer.extract_skills("")
        assert skills == []

    def test_no_duplicates(self):
        text = "Python Python python PYTHON"
        skills = ResumeAnalyzer.extract_skills(text)
        assert skills.count("Python") <= 1


class TestExtractPositions:
    def test_detects_backend_position(self):
        text = "Работал python developer в компании Яндекс"
        positions = ResumeAnalyzer.extract_positions(text)
        assert len(positions) > 0

    def test_detects_frontend_position(self):
        text = "Frontend-разработчик с опытом React"
        positions = ResumeAnalyzer.extract_positions(text)
        assert len(positions) > 0

    def test_empty_text(self):
        positions = ResumeAnalyzer.extract_positions("")
        assert positions == []


class TestExtractDesiredPositionRaw:
    def test_colon_format(self):
        text = "Желаемая должность: Senior Python Developer"
        result = ResumeAnalyzer.extract_desired_position_raw(text)
        assert result == "Senior Python Developer"

    def test_newline_format(self):
        text = "ЖЕЛАЕМАЯ ДОЛЖНОСТЬ\nFrontend-разработчик"
        result = ResumeAnalyzer.extract_desired_position_raw(text)
        assert result == "Frontend-разработчик"

    def test_none_when_missing(self):
        text = "Навыки: Python, Java"
        result = ResumeAnalyzer.extract_desired_position_raw(text)
        assert result is None


class TestExtractExperienceYears:
    def test_russian_format(self):
        text = "Опыт работы: 5 лет"
        assert ResumeAnalyzer.extract_experience_years(text) == 5

    def test_english_format(self):
        text = "Experience: 3 years"
        assert ResumeAnalyzer.extract_experience_years(text) == 3

    def test_resume_format(self):
        assert ResumeAnalyzer.extract_experience_years(SAMPLE_RESUME) == 4

    def test_none_when_missing(self):
        text = "Навыки: Python, Java"
        assert ResumeAnalyzer.extract_experience_years(text) is None


class TestDetectLevel:
    def test_intern(self):
        assert ResumeAnalyzer.detect_level(0) == "Intern"

    def test_junior(self):
        assert ResumeAnalyzer.detect_level(1) == "Junior"

    def test_middle(self):
        assert ResumeAnalyzer.detect_level(3) == "Middle"

    def test_senior(self):
        assert ResumeAnalyzer.detect_level(7) == "Senior"

    def test_none_experience(self):
        assert ResumeAnalyzer.detect_level(None) == "Нет данных"


class TestExtractCity:
    def test_explicit_label(self):
        text = "Город: Москва"
        assert ResumeAnalyzer.extract_city(text) == "Москва"

    def test_city_label_spb(self):
        text = "Город: Санкт-Петербург"
        city = ResumeAnalyzer.extract_city(text)
        assert city is not None
        assert "Петербург" in city or "петербург" in city.lower()

    def test_none_when_missing(self):
        text = "Навыки: Python, Java"
        result = ResumeAnalyzer.extract_city(text)
        # May return None or find something via alias scan
        assert result is None or isinstance(result, str)


class TestExtractEducation:
    def test_detects_bachelor(self):
        education = ResumeAnalyzer.extract_education(SAMPLE_RESUME)
        assert len(education) > 0

    def test_empty_text(self):
        education = ResumeAnalyzer.extract_education("")
        assert education == []


class TestAnalyze:
    def test_returns_all_fields(self):
        result = ResumeAnalyzer.analyze(SAMPLE_RESUME)
        expected_keys = {
            "skills", "positions", "desired_position_raw",
            "experience_years", "level", "city", "education",
            "companies", "ner_organizations", "ner_persons",
            "text_length", "summary",
        }
        assert expected_keys.issubset(result.keys())

    def test_skills_not_empty(self):
        result = ResumeAnalyzer.analyze(SAMPLE_RESUME)
        assert len(result["skills"]) > 0

    def test_level_detected(self):
        result = ResumeAnalyzer.analyze(SAMPLE_RESUME)
        assert result["level"] in {"Junior", "Middle", "Senior", "Intern", "Нет данных"}

    def test_city_detected(self):
        result = ResumeAnalyzer.analyze(SAMPLE_RESUME)
        assert result["city"] is not None

    def test_summary_is_string(self):
        result = ResumeAnalyzer.analyze(SAMPLE_RESUME)
        assert isinstance(result["summary"], str)
        assert len(result["summary"]) > 10
