"""Unit-тесты для MatchingService."""

import pytest
from app.services.embedding_service import EmbeddingService
from app.services.matching_service import MatchingService


class TestLevelMatchScore:
    def test_same_level(self):
        assert MatchingService._level_match_score("Middle", "Middle") == 1.0

    def test_one_step(self):
        assert MatchingService._level_match_score("Junior", "Middle") == 0.5

    def test_unknown_is_neutral(self):
        assert MatchingService._level_match_score("Unknown", "Senior") == 0.5
        assert MatchingService._level_match_score("Middle", "Unknown") == 0.5

    def test_far_apart(self):
        assert MatchingService._level_match_score("Intern", "Senior") == 0.0


class TestNormalizeLevel:
    def test_junior(self):
        assert MatchingService._normalize_level("Junior") == "Junior"

    def test_middle_from_years(self):
        assert MatchingService._normalize_level("От 3 до 6 лет") == "Middle"

    def test_senior_from_years(self):
        assert MatchingService._normalize_level("Более 6 лет") == "Senior"

    def test_junior_from_one_year(self):
        result = MatchingService._normalize_level("От 1 года до 3 лет")
        assert result == "Junior"

    def test_unknown_for_empty(self):
        assert MatchingService._normalize_level("") == "Unknown"

    def test_unknown_for_none(self):
        assert MatchingService._normalize_level(None) == "Unknown"


class TestPositionScore:
    def test_exact_match(self):
        score = MatchingService._position_score(
            "Python Developer", {"Python Developer"}
        )
        assert score == 1.0

    def test_partial_match(self):
        score = MatchingService._position_score(
            "Senior Python Developer", {"Python Developer"}
        )
        assert score >= 0.5

    def test_no_match(self):
        score = MatchingService._position_score(
            "iOS Developer", {"Python Developer"}
        )
        assert score <= 0.5

    def test_empty_resume_positions(self):
        score = MatchingService._position_score("Python Developer", set())
        assert score == 0.0

    def test_empty_vacancy_position(self):
        score = MatchingService._position_score("", {"Python Developer"})
        assert score == 0.0


class TestBuildVacancyText:
    def test_builds_combined_text(self):
        vacancy = {
            "title": "Python Developer",
            "description": "Build web apps",
            "skills": ["Python", "FastAPI"],
            "position": "Backend Developer",
        }
        text = MatchingService._build_vacancy_text(vacancy)
        assert "Python Developer" in text
        assert "Build web apps" in text
        assert "Python" in text

    def test_handles_missing_fields(self):
        vacancy = {"title": "QA"}
        text = MatchingService._build_vacancy_text(vacancy)
        assert "QA" in text

    def test_semantic_vacancy_truncates_long_description(self):
        long_desc = "A" * 5000
        vacancy = {
            "title": "T",
            "description": long_desc,
            "skills": ["X"],
            "position": "P",
        }
        text = MatchingService.build_semantic_vacancy_text(vacancy)
        assert "AAAA" in text
        assert len(text) < len(long_desc) + 200


class TestSemanticProfile:
    def test_includes_desired_and_skills(self):
        s = MatchingService.build_semantic_profile_resume(
            full_text="",
            skills=["Python", "FastAPI"],
            positions=["Backend Developer"],
            desired_position_raw="Senior Python",
            summary=None,
        )
        assert "Senior Python" in s
        assert "Python" in s
        assert "Backend Developer" in s


class TestRankVacancies:
    def test_returns_sorted_by_relevance(self):
        vacancies = [
            {
                "id": "1", "title": "Java Developer", "company": "X",
                "source": "hh", "position": "Java", "level": "Junior",
                "description": "Java Spring", "skills": ["Java", "Spring"],
            },
            {
                "id": "2", "title": "Python Developer", "company": "Y",
                "source": "hh", "position": "Python", "level": "Middle",
                "description": "Python FastAPI Django",
                "skills": ["Python", "FastAPI", "Django"],
            },
        ]
        ranked = MatchingService.rank_vacancies(
            resume_text="Python FastAPI Django разработчик",
            resume_skills=["Python", "FastAPI", "Django"],
            resume_positions=["Python Developer"],
            resume_level="Middle",
            vacancies=vacancies,
        )
        assert len(ranked) == 2
        assert ranked[0]["relevance"] >= ranked[1]["relevance"]

    def test_includes_score_breakdown(self):
        vacancies = [{
            "id": "1", "title": "Test", "company": "X",
            "source": "hh", "position": "Test", "level": "Junior",
            "description": "Test", "skills": ["Python"],
        }]
        ranked = MatchingService.rank_vacancies(
            "Python developer", ["Python"], ["Developer"], "Junior", vacancies
        )
        assert "score_breakdown" in ranked[0]
        assert "semantic" in ranked[0]["score_breakdown"]

    def test_matched_and_missing_skills(self):
        vacancies = [{
            "id": "1", "title": "Test", "company": "X",
            "source": "hh", "position": "Test", "level": "Junior",
            "description": "Test", "skills": ["Python", "Django", "React"],
        }]
        ranked = MatchingService.rank_vacancies(
            "Python Django developer",
            ["Python", "Django"],
            ["Developer"], "Junior", vacancies,
        )
        assert "Python" in ranked[0]["matched_skills"]
        assert "Django" in ranked[0]["matched_skills"]
        assert "React" in ranked[0]["missing_skills"]

    def test_empty_vacancies(self):
        ranked = MatchingService.rank_vacancies(
            "Python developer", ["Python"], ["Developer"], "Junior", []
        )
        assert ranked == []


class TestVacancyFitsResumeLevel:
    def test_junior_resume_rejects_senior_vacancy(self):
        vac = {"title": "Python Senior Developer", "level": "Нет данных", "position": ""}
        assert not MatchingService.vacancy_fits_resume_level(vac, "Junior")

    def test_junior_resume_accepts_middle(self):
        vac = {"title": "Python Developer", "level": "Middle", "position": ""}
        assert MatchingService.vacancy_fits_resume_level(vac, "Junior")

    def test_falls_back_to_experience_years_when_level_unknown(self):
        vac = {"title": "Senior Engineer", "level": "Нет данных", "position": ""}
        assert not MatchingService.vacancy_fits_resume_level(
            vac, "Нет данных", experience_years=1
        )


class TestMarketPrioritization:
    def test_junior_excludes_senior(self, monkeypatch):
        monkeypatch.setattr(
            EmbeddingService,
            "cosine_similarities",
            staticmethod(lambda q, docs: [1.0] * len(docs)),
        )
        ranked = [
            {"title": "Lead", "level": "Senior", "relevance": 95.0},
            {"title": "Dev", "level": "Middle", "relevance": 40.0},
        ]
        out = MatchingService.prioritize_market_vacancies_for_analysis(
            ranked, "Python", "Junior"
        )
        assert len(out) == 1
        assert out[0]["level"] == "Middle"

    def test_title_priority_before_relevance(self, monkeypatch):
        monkeypatch.setattr(
            EmbeddingService,
            "cosine_similarities",
            staticmethod(lambda q, docs: [0.15, 0.95]),
        )
        ranked = [
            {"title": "Other vacancy", "level": "Middle", "relevance": 88.0},
            {"title": "Python Backend Developer", "level": "Middle", "relevance": 35.0},
        ]
        out = MatchingService.prioritize_market_vacancies_for_analysis(
            ranked, "Python Backend", "Middle"
        )
        assert out[0]["title"] == "Python Backend Developer"
