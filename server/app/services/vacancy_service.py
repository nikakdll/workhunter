import json
import re
from pathlib import Path
from typing import Any

import requests
from app.ml.resume_analyzer import ResumeAnalyzer
from app.ml.city_dictionary import city_to_hh_area_id
from app.ml.role_classifier import RoleClassifier


class VacancyService:
    DATA_PATH = Path(__file__).resolve().parents[3] / "data" / "vacancies" / "sample_vacancies.json"
    HH_API_URL = "https://api.hh.ru/vacancies"
    TRUDVSEM_API_URL = "http://opendata.trudvsem.ru/api/v1/vacancies"
    HH_DETAIL_LIMIT = 10

    @staticmethod
    def _load_local_vacancies() -> list[dict]:
        if not VacancyService.DATA_PATH.exists():
            raise FileNotFoundError(
                f"Файл вакансий не найден: {VacancyService.DATA_PATH}"
            )

        with open(VacancyService.DATA_PATH, "r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def _build_search_text(
        resume_skills: list[str],
        resume_positions: list[str],
        desired_position_raw: str | None = None,
    ) -> str:
        """
        Строит поисковый запрос для API вакансий.

        Приоритет:
        1. Желаемая должность из резюме (raw-текст — самый точный сигнал).
        2. ML-классификация роли по BERT (RoleClassifier).
        3. Позиции из словаря.
        4. Навыки.
        """
        return RoleClassifier.best_search_query(
            desired_position_raw=desired_position_raw,
            skills=resume_skills,
            positions=resume_positions,
        )

    @staticmethod
    def _extract_key_skills(item: dict[str, Any]) -> list[str]:
        key_skills = item.get("key_skills", [])
        skills = [skill.get("name", "").strip() for skill in key_skills if skill.get("name")]
        return sorted(list({skill for skill in skills if skill}))

    @staticmethod
    def _clean_html(text: str) -> str:
        cleaned = re.sub(r"<[^>]+>", " ", text or "")
        return re.sub(r"\s+", " ", cleaned).strip()

    @staticmethod
    def _deduplicate_vacancies(vacancies: list[dict]) -> list[dict]:
        seen: set[tuple[str, str]] = set()
        unique: list[dict] = []
        for vacancy in vacancies:
            key = (
                str(vacancy.get("title", "")).strip().lower(),
                str(vacancy.get("company", "")).strip().lower(),
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(vacancy)
        return unique

    @staticmethod
    def _fetch_hh_vacancy_detail(vacancy_id: str, headers: dict[str, str]) -> dict[str, Any] | None:
        try:
            response = requests.get(
                f"{VacancyService.HH_API_URL}/{vacancy_id}",
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except Exception:
            return None

    @staticmethod
    def _normalize_hh_item(item: dict[str, Any]) -> dict:
        name = item.get("name", "")
        employer = item.get("employer") or {}
        snippet = item.get("snippet") or {}
        requirement = snippet.get("requirement") or ""
        responsibility = snippet.get("responsibility") or ""
        raw_description = f"{requirement} {responsibility}".strip()
        description = VacancyService._clean_html(raw_description)

        experience = item.get("experience") or {}
        level_name = experience.get("name", "Unknown")
        extracted_skills = ResumeAnalyzer.extract_skills(f"{name}. {description}")
        key_skills = VacancyService._extract_key_skills(item)
        merged_skills = sorted(list({*key_skills, *extracted_skills}))

        return {
            "id": item.get("id"),
            "title": name or "Нет данных",
            "company": employer.get("name") or "Нет данных",
            "source": "HeadHunter",
            "position": name or "Нет данных",
            "level": level_name if level_name and level_name != "Unknown" else "Нет данных",
            "description": description,
            "skills": merged_skills,
            "url": item.get("alternate_url"),
        }

    @staticmethod
    def _enrich_with_hh_details(items: list[dict[str, Any]], headers: dict[str, str]) -> list[dict[str, Any]]:
        enriched: list[dict[str, Any]] = []
        for idx, item in enumerate(items):
            if idx >= VacancyService.HH_DETAIL_LIMIT:
                enriched.append(item)
                continue

            vacancy_id = item.get("id")
            if not vacancy_id:
                enriched.append(item)
                continue

            detail = VacancyService._fetch_hh_vacancy_detail(str(vacancy_id), headers)
            if not detail:
                enriched.append(item)
                continue

            snippet = item.get("snippet") or {}
            requirement = snippet.get("requirement") or ""
            responsibility = snippet.get("responsibility") or ""
            description = VacancyService._clean_html(
                f"{detail.get('description', '')} {requirement} {responsibility}"
            )

            detail_skills = VacancyService._extract_key_skills(detail)
            extracted_skills = ResumeAnalyzer.extract_skills(
                f"{detail.get('name', item.get('name', ''))}. {description}"
            )
            merged_skills = sorted(list({*detail_skills, *extracted_skills}))

            merged_item = dict(item)
            merged_item["description"] = description
            merged_item["key_skills"] = [{"name": s} for s in merged_skills]
            enriched.append(merged_item)

        return enriched

    @staticmethod
    def _fetch_hh_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 30,
        city: str | None = None,
        desired_position_raw: str | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {
            "text": VacancyService._build_search_text(
                resume_skills, resume_positions, desired_position_raw
            ),
            "per_page": limit,
            "page": 0,
            "only_with_salary": "false",
        }
        if city:
            area_id = city_to_hh_area_id(city)
            if area_id:
                params["area"] = area_id

        headers = {"User-Agent": "WorkHunter/1.0 (educational project)"}

        response = requests.get(
            VacancyService.HH_API_URL,
            params=params,
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])
        enriched_items = VacancyService._enrich_with_hh_details(items, headers)
        normalized = [VacancyService._normalize_hh_item(item) for item in enriched_items]
        return VacancyService._deduplicate_vacancies(normalized)

    @staticmethod
    def _make_trudvsem_url(vacancy: dict[str, Any]) -> str | None:
        """
        Строит рабочую ссылку на вакансию Trudvsem.

        Поле vac_url из API нередко содержит внутренний адрес opendata.trudvsem.ru,
        который не открывается в браузере. Вместо него формируем прямую ссылку
        на публичный портал «Работа России».
        """
        vacancy_id = vacancy.get("id")
        if vacancy_id:
            return f"https://trudvsem.ru/vacancy/card/{vacancy_id}"
        # Если у вакансии нет id — попробуем vac_url, только если это http(s) ссылка
        raw_url = vacancy.get("vac_url") or ""
        if raw_url.startswith("http") and "opendata" not in raw_url:
            return raw_url
        return None

    @staticmethod
    def _normalize_trudvsem_item(item: dict[str, Any]) -> dict:
        vacancy = item.get("vacancy", {})
        title = vacancy.get("job-name", "")
        company = (vacancy.get("company") or {}).get("name", "Unknown")
        description = VacancyService._clean_html(
            f"{vacancy.get('duty', '')} {vacancy.get('requirement', '')} {vacancy.get('requirements', '')}"
        )
        level = vacancy.get("qualification", "Unknown")
        extracted_skills = ResumeAnalyzer.extract_skills(f"{title}. {description}")
        skills = sorted(list(set(extracted_skills)))

        return {
            "id": vacancy.get("id"),
            "title": title or "Нет данных",
            "company": company if company and company != "Unknown" else "Нет данных",
            "source": "Trudvsem",
            "position": title or "Нет данных",
            "level": level if level and level != "Unknown" else "Нет данных",
            "description": description,
            "skills": skills,
            "url": VacancyService._make_trudvsem_url(vacancy),
        }

    @staticmethod
    def _fetch_trudvsem_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 20,
        city: str | None = None,
        desired_position_raw: str | None = None,
    ) -> list[dict]:
        primary_query = VacancyService._build_search_text(
            resume_skills, resume_positions, desired_position_raw
        )
        candidate_queries = [
            primary_query,
            resume_positions[0] if resume_positions else None,
            "разработчик",
        ]
        candidate_queries = [q for q in candidate_queries if q]

        merged: list[dict] = []
        for query in candidate_queries:
            params: dict[str, Any] = {"offset": 0, "limit": limit, "text": query}
            if city:
                params["regionName"] = city
            response = requests.get(VacancyService.TRUDVSEM_API_URL, params=params, timeout=12)
            response.raise_for_status()
            payload = response.json()
            items = payload.get("results", {}).get("vacancies", [])
            normalized = [VacancyService._normalize_trudvsem_item(item) for item in items]
            merged.extend(normalized)
            if merged:
                break

        return VacancyService._deduplicate_vacancies(merged)

    @staticmethod
    def load_vacancies(
        resume_skills: list[str] | None = None,
        resume_positions: list[str] | None = None,
        city: str | None = None,
        desired_position_raw: str | None = None,
        limit: int = 30,
    ) -> list[dict]:
        result = VacancyService.load_vacancies_with_meta(
            resume_skills=resume_skills,
            resume_positions=resume_positions,
            city=city,
            desired_position_raw=desired_position_raw,
            limit=limit,
        )
        return result["vacancies"]

    @staticmethod
    def load_vacancies_with_meta(
        resume_skills: list[str] | None = None,
        resume_positions: list[str] | None = None,
        city: str | None = None,
        desired_position_raw: str | None = None,
        limit: int = 30,
    ) -> dict[str, Any]:
        skills = resume_skills or []
        positions = resume_positions or []

        hh_vacancies: list[dict] = []
        trudvsem_vacancies: list[dict] = []
        errors: list[str] = []

        try:
            hh_vacancies = VacancyService._fetch_hh_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=limit,
                city=city,
                desired_position_raw=desired_position_raw,
            )
        except Exception as exc:
            errors.append(f"HeadHunter error: {exc}")

        try:
            trudvsem_vacancies = VacancyService._fetch_trudvsem_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=max(10, limit // 2),
                city=city,
                desired_position_raw=desired_position_raw,
            )
        except Exception as exc:
            errors.append(f"Trudvsem error: {exc}")

        merged = VacancyService._deduplicate_vacancies([*hh_vacancies, *trudvsem_vacancies])
        if merged:
            providers = []
            if hh_vacancies:
                providers.append("HeadHunter")
            if trudvsem_vacancies:
                providers.append("Trudvsem")
            provider_name = "+".join(providers) if providers else "Mixed"
            return {
                "vacancies": merged,
                "provider": provider_name,
                "fallback_reason": "; ".join(errors) if errors else None,
            }

        return {
            "vacancies": VacancyService._load_local_vacancies(),
            "provider": "Local Mock",
            "fallback_reason": "; ".join(errors) if errors else "External providers returned empty result",
        }