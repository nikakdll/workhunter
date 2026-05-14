import logging
import re
import time
from typing import Any

import requests
from app.services.hh_token import build_hh_request_headers, clear_token_cache
from app.ml.skill_matcher import extract_raw_skills
from app.ml.vacancy_skills import extract_skills_for_vacancy, filter_vacancy_skill_list
from app.ml.city_dictionary import city_to_hh_area_id
from app.ml.role_classifier import RoleClassifier
from app.services.location_hints import text_suggests_remote_work
from app.services.rabota_serp import fetch_rabota_serp, fetch_rabota_vacancy_detail_html

logger = logging.getLogger(__name__)


class VacancyService:
    HH_API_URL = "https://api.hh.ru/vacancies"
    TRUDVSEM_API_URL = "http://opendata.trudvsem.ru/api/v1/vacancies"
    HABR_API_URL = "https://career.habr.com/api/frontend/vacancies"
    HH_DETAIL_LIMIT = 10
    # Полная страница /vacancy/{id}/ — для **каждой** вакансии, которую отдаём (см. n_enrich).
    # Раньше было 10: карточки с 11-го в выдаче оставались с коротким сниппетом → в навыках только «Python».
    RABOTA_DETAIL_LIMIT = 50
    # HH API: User-Agent обязателен; при HH_CLIENT_ID + HH_CLIENT_SECRET — OAuth2
    # client_credentials и заголовок Authorization: Bearer (см. hh_token.py).
    HABR_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Accept-Language": "ru-RU,ru;q=0.9",
    }

    @staticmethod
    def _build_search_text(
        resume_skills: list[str],
        resume_positions: list[str],
        desired_position_raw: str | None = None,
        resume_text: str | None = None,
    ) -> str:
        """
        Строит поисковый запрос для API вакансий.

        Приоритет:
        1. Желаемая должность из резюме (raw-текст — самый точный сигнал).
        2. ML-классификация роли по BERT (RoleClassifier).
        3. Позиции из анализа (ML).
        4. Навыки.
        """
        return RoleClassifier.best_search_query(
            desired_position_raw=desired_position_raw,
            skills=resume_skills,
            positions=resume_positions,
            resume_text=resume_text,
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

    _VALID_SKILL = re.compile(r"^[A-Za-z][A-Za-z0-9.#+\-_/ ]*[A-Za-z0-9.#+)]*$")
    _MAX_RAW_LEN = 25

    @staticmethod
    def _merge_skills(dict_skills: list[str], text_for_raw: str) -> list[str]:
        """Объединяет словарные навыки с raw-навыками из текста.
        Из raw берутся только короткие латинские токены,
        похожие на названия технологий.
        """
        raw = extract_raw_skills(text_for_raw)
        seen = {s.lower() for s in dict_skills}
        merged = list(dict_skills)
        for rs in raw:
            low = rs.lower()
            if (
                low not in seen
                and 2 <= len(rs) <= VacancyService._MAX_RAW_LEN
                and VacancyService._VALID_SKILL.match(rs)
            ):
                merged.append(rs)
                seen.add(low)
        return sorted(merged)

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
    def _fetch_hh_vacancy_detail(vacancy_id: str, headers: dict[str, str] | None = None) -> dict[str, Any] | None:
        h = headers or build_hh_request_headers()
        for attempt in range(2):
            try:
                response = requests.get(
                    f"{VacancyService.HH_API_URL}/{vacancy_id}",
                    headers=h,
                    timeout=10,
                )
                if response.status_code == 401 and attempt == 0 and h.get("Authorization"):
                    clear_token_cache()
                    h = build_hh_request_headers()
                    continue
                response.raise_for_status()
                return response.json()
            except Exception:
                return None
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
        dict_skills = extract_skills_for_vacancy(f"{name}. {description}")
        key_skills = VacancyService._extract_key_skills(item)
        base_skills = sorted({*key_skills, *dict_skills})
        merged_skills = VacancyService._merge_skills(base_skills, f"{name}. {description}")
        merged_skills = filter_vacancy_skill_list(merged_skills)

        area = item.get("area") or {}
        vacancy_city = area.get("name", "")
        schedule = item.get("schedule") or {}
        is_remote = schedule.get("id") == "remote"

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
            "vacancy_city": vacancy_city,
            "is_remote": is_remote,
        }

    @staticmethod
    def _enrich_with_hh_details(items: list[dict[str, Any]], headers: dict[str, str] | None = None) -> list[dict[str, Any]]:
        h = headers or build_hh_request_headers()
        enriched: list[dict[str, Any]] = []
        for idx, item in enumerate(items):
            if idx >= VacancyService.HH_DETAIL_LIMIT:
                enriched.append(item)
                continue

            vacancy_id = item.get("id")
            if not vacancy_id:
                enriched.append(item)
                continue

            detail = VacancyService._fetch_hh_vacancy_detail(
                str(vacancy_id),
                headers=h,
            )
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
            extracted_skills = extract_skills_for_vacancy(
                f"{detail.get('name', item.get('name', ''))}. {description}"
            )
            merged_skills = filter_vacancy_skill_list(
                sorted({*detail_skills, *extracted_skills})
            )

            merged_item = dict(item)
            merged_item["description"] = description
            merged_item["key_skills"] = [{"name": s} for s in merged_skills]
            enriched.append(merged_item)

        return enriched

    @staticmethod
    def _hh_get(url: str, params: dict, retries: int = 2) -> dict:
        """
        GET-запрос к HH API.
        403 — немедленно выбрасывает исключение (не помогают retry).
        Сетевые ошибки (timeout, 5xx) — повтор с паузой.
        """
        delay = 1.5
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                headers = build_hh_request_headers()
                resp = requests.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=12,
                )
                if resp.status_code == 401 and headers.get("Authorization"):
                    clear_token_cache()
                    headers = build_hh_request_headers()
                    resp = requests.get(
                        url,
                        params=params,
                        headers=headers,
                        timeout=12,
                    )
                if resp.status_code == 403:
                    logger.warning("HH API 403 Forbidden. URL: %s", resp.url)
                    raise requests.HTTPError(
                        f"403 Forbidden: HH API заблокировал запрос (User-Agent или IP). URL: {resp.url}",
                        response=resp,
                    )
                if resp.status_code == 429:
                    logger.warning("HH API 429 rate-limit (attempt %d/%d), pause %.1fs", attempt + 1, retries, delay)
                    time.sleep(delay)
                    delay *= 2
                    continue
                resp.raise_for_status()
                return resp.json()
            except requests.HTTPError:
                raise
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning("HH API request error (attempt %d/%d): %s", attempt + 1, retries, exc)
                time.sleep(delay)
                delay *= 2
        raise last_exc or requests.HTTPError("HH API недоступен")

    @staticmethod
    def _level_to_hh_experience(level: str | None) -> list[str]:
        """Маппинг уровня из резюме на фильтр experience HH API.

        Возвращает диапазон из двух смежных значений, чтобы вакансии
        соответствовали текущему опыту ± одна ступень.
        """
        if not level:
            return []
        lvl = level.lower()
        if lvl == "intern":
            return ["noExperience", "between1And3"]
        if lvl == "junior":
            return ["noExperience", "between1And3"]
        if lvl == "middle":
            return ["between1And3", "between3And6"]
        if lvl == "senior":
            return ["between3And6", "moreThan6"]
        return []

    @staticmethod
    def _level_to_habr_qid(level: str | None) -> int | None:
        """Маппинг уровня из резюме на qualification_id Habr Career API."""
        if not level:
            return None
        lvl = level.lower()
        if lvl == "intern":
            return 1
        if lvl == "junior":
            return 3
        if lvl == "middle":
            return 4
        if lvl == "senior":
            return 5
        return None

    @staticmethod
    def _fetch_hh_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 20,
        city: str | None = None,
        desired_position_raw: str | None = None,
        resume_text: str | None = None,
        level: str | None = None,
    ) -> list[dict]:
        search_text = VacancyService._build_search_text(
            resume_skills,
            resume_positions,
            desired_position_raw,
            resume_text=resume_text,
        )
        base_params: dict[str, Any] = {
            "text": search_text,
            "per_page": min(limit, 20),
            "page": 0,
            "only_with_salary": "false",
        }

        experience_filter = VacancyService._level_to_hh_experience(level)
        if experience_filter:
            base_params["experience"] = experience_filter

        area_id = city_to_hh_area_id(city) if city else None

        # Попытка 1: с фильтром по городу
        if area_id:
            try:
                payload = VacancyService._hh_get(
                    VacancyService.HH_API_URL,
                    {**base_params, "area": area_id},
                )
                items = payload.get("items", [])
                if items:
                    enriched = VacancyService._enrich_with_hh_details(
                        items,
                        headers=build_hh_request_headers(),
                    )
                    return VacancyService._deduplicate_vacancies(
                        [VacancyService._normalize_hh_item(i) for i in enriched]
                    )
                logger.info("HH returned 0 items with area=%s, retrying without area", area_id)
            except requests.HTTPError as exc:
                # 403 / 5xx — нет смысла пробовать без area, сразу пробрасываем
                raise
            except Exception as exc:
                logger.warning("HH fetch with area failed (%s), retrying without area filter", exc)

        # Попытка 2: без фильтра по городу (по всей России)
        payload = VacancyService._hh_get(VacancyService.HH_API_URL, base_params)
        items = payload.get("items", [])
        enriched = VacancyService._enrich_with_hh_details(
            items,
            headers=build_hh_request_headers(),
        )
        return VacancyService._deduplicate_vacancies(
            [VacancyService._normalize_hh_item(i) for i in enriched]
        )

    @staticmethod
    def _make_trudvsem_url(vacancy: dict[str, Any]) -> str | None:
        """
        Строит рабочую ссылку на вакансию на портале «Работа России».

        Формат: https://trudvsem.ru/vacancy/card/{companycode}/{vacancy_id}
        Без companycode ссылка не работает (404).
        """
        vacancy_id = vacancy.get("id")
        company = vacancy.get("company") or {}
        company_code = company.get("companycode") or company.get("ogrn")
        if vacancy_id and company_code:
            return f"https://trudvsem.ru/vacancy/card/{company_code}/{vacancy_id}"
        raw_url = vacancy.get("vac_url") or ""
        if raw_url.startswith("http") and "opendata" not in raw_url:
            return raw_url
        return None

    @staticmethod
    def _normalize_trudvsem_item(item: dict[str, Any]) -> dict:
        vacancy = item.get("vacancy", {})
        title = vacancy.get("job-name", "")
        company_data = vacancy.get("company") or {}
        company = company_data.get("name", "Unknown")
        description = VacancyService._clean_html(
            f"{vacancy.get('duty', '')} {vacancy.get('requirement', '')} {vacancy.get('requirements', '')}"
        )
        level = vacancy.get("qualification", "Unknown")
        full_text = f"{title}. {description}"
        skills = extract_skills_for_vacancy(full_text)
        skills = filter_vacancy_skill_list(skills)

        addresses = vacancy.get("addresses") or {}
        address = addresses.get("address") or [{}]
        vacancy_city = ""
        if isinstance(address, list) and address:
            location = address[0].get("location", "")
            vacancy_city = location.split(",")[0].strip() if location else ""
        elif isinstance(address, dict):
            location = address.get("location", "")
            vacancy_city = location.split(",")[0].strip() if location else ""

        is_remote = text_suggests_remote_work(full_text)
        if is_remote and not (vacancy_city or "").strip():
            vacancy_city = "Удалённая работа"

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
            "vacancy_city": vacancy_city,
            "is_remote": is_remote,
        }

    @staticmethod
    def _normalize_habr_item(item: dict[str, Any]) -> dict:
        title = item.get("title", "")
        company = (item.get("company") or {}).get("title", "")
        skills_raw = item.get("skills") or []
        skills = sorted({s.get("title", "").strip() for s in skills_raw if s.get("title")})

        divisions = item.get("divisions") or []
        division_text = " ".join(d.get("title", "") for d in divisions)

        locations = item.get("locations") or []
        location_text = ", ".join(loc.get("title", "") for loc in locations)

        salary = item.get("salary") or {}
        salary_parts = []
        if salary.get("from"):
            salary_parts.append(f"от {salary['from']}")
        if salary.get("to"):
            salary_parts.append(f"до {salary['to']}")
        salary_text = " ".join(salary_parts)
        if salary_text and salary.get("currency"):
            salary_text += f" {salary['currency']}"

        description_parts = [division_text, location_text, salary_text]
        description = " ".join(p for p in description_parts if p).strip()

        qualification = item.get("qualification") or item.get("salaryQualification") or ""
        vacancy_id = item.get("id")
        href = item.get("href") or ""
        url = f"https://career.habr.com{href}" if href else None

        dict_skills = extract_skills_for_vacancy(f"{title}. {' '.join(skills)}")
        base_skills = sorted({*skills, *dict_skills})
        merged_skills = VacancyService._merge_skills(base_skills, f"{title}. {description}")
        merged_skills = filter_vacancy_skill_list(merged_skills)

        is_remote = item.get("remote", False) or any(
            "удал" in (loc.get("title") or "").lower() for loc in locations
        )

        return {
            "id": str(vacancy_id) if vacancy_id else None,
            "title": title or "Нет данных",
            "company": company or "Нет данных",
            "source": "Habr Career",
            "position": title or "Нет данных",
            "level": qualification if qualification else "Нет данных",
            "description": description,
            "skills": merged_skills,
            "url": url,
            "vacancy_city": location_text,
            "is_remote": is_remote,
        }

    _HABR_CITY_IDS: dict[str, int] = {
        "Москва": 678,
        "Санкт-Петербург": 679,
        "Екатеринбург": 693,
        "Новосибирск": 717,
        "Казань": 700,
        "Нижний Новгород": 715,
        "Воронеж": 690,
        "Краснодар": 703,
        "Самара": 730,
        "Челябинск": 743,
        "Ростов-на-Дону": 728,
        "Пермь": 721,
        "Красноярск": 704,
        "Томск": 738,
        "Минск": 756,
    }

    @staticmethod
    def _fetch_habr_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 10,
        desired_position_raw: str | None = None,
        resume_text: str | None = None,
        level: str | None = None,
        city: str | None = None,
    ) -> list[dict]:
        search_text = VacancyService._build_search_text(
            resume_skills,
            resume_positions,
            desired_position_raw,
            resume_text=resume_text,
        )
        params: dict[str, Any] = {
            "q": search_text,
            "page": 1,
            "per_page": min(limit, 15),
            "type": "all",
        }

        qid = VacancyService._level_to_habr_qid(level)
        habr_city_id = VacancyService._HABR_CITY_IDS.get(city) if city else None

        attempts: list[dict[str, Any]] = []
        base = dict(params)
        if habr_city_id and qid is not None:
            attempts.append({**base, "qid": qid, "city_id": habr_city_id, "remote": "true"})
            attempts.append({**base, "city_id": habr_city_id, "remote": "true"})
            attempts.append({**base, "qid": qid})
            attempts.append(base)
        elif habr_city_id:
            attempts.append({**base, "city_id": habr_city_id, "remote": "true"})
            attempts.append(base)
        elif qid is not None:
            attempts.append({**base, "qid": qid})
            attempts.append(base)
        else:
            attempts.append(base)

        try:
            for attempt_params in attempts:
                resp = requests.get(
                    VacancyService.HABR_API_URL,
                    params=attempt_params,
                    headers=VacancyService.HABR_HEADERS,
                    timeout=12,
                )
                resp.raise_for_status()
                data = resp.json()
                items = data.get("list") or []
                if items:
                    normalized = [VacancyService._normalize_habr_item(item) for item in items]
                    return VacancyService._deduplicate_vacancies(normalized)
                logger.info(
                    "Habr returned 0 items for params=%s, trying next fallback",
                    {k: v for k, v in attempt_params.items() if k != "q"},
                )
            return []
        except Exception as exc:
            logger.warning("Habr Career fetch failed: %s", exc)
            raise

    @staticmethod
    def _fetch_trudvsem_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 20,
        city: str | None = None,
        desired_position_raw: str | None = None,
        resume_text: str | None = None,
    ) -> list[dict]:
        primary_query = VacancyService._build_search_text(
            resume_skills,
            resume_positions,
            desired_position_raw,
            resume_text=resume_text,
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
    def _normalize_rabota_serp_item(raw: dict[str, Any]) -> dict:
        title = raw.get("title") or "Нет данных"
        company = raw.get("company") or "Нет данных"
        description = VacancyService._clean_html(raw.get("description") or "")
        full_text = f"{title}. {description}"
        skills = filter_vacancy_skill_list(extract_skills_for_vacancy(full_text))
        is_remote = bool(raw.get("is_remote")) or text_suggests_remote_work(full_text)
        address = (raw.get("address_text") or "").strip()
        if is_remote and not address:
            address = "Удалённая работа"

        return {
            "id": f"rr-{raw.get('id')}",
            "title": title,
            "company": company,
            "source": "Rabota.ru",
            "position": title,
            "level": "Нет данных",
            "description": description,
            "skills": skills,
            "url": raw.get("url"),
            "vacancy_city": address,
            "is_remote": is_remote,
        }

    @staticmethod
    def _fetch_rabota_vacancies(
        resume_skills: list[str],
        resume_positions: list[str],
        limit: int = 20,
        city: str | None = None,
        desired_position_raw: str | None = None,
        resume_text: str | None = None,
    ) -> list[dict]:
        q = VacancyService._build_search_text(
            resume_skills,
            resume_positions,
            desired_position_raw,
            resume_text=resume_text,
        )
        try:
            raw_list = fetch_rabota_serp(q, city=city)
        except Exception:
            raise
        if not raw_list:
            return []
        n_enrich = min(
            len(raw_list),
            max(limit, 1),
            VacancyService.RABOTA_DETAIL_LIMIT,
        )
        for r in raw_list[:n_enrich]:
            rid = r.get("id")
            if not rid:
                continue
            detail_html = fetch_rabota_vacancy_detail_html(str(rid))
            if detail_html:
                r["description"] = detail_html

        seen: set[str] = set()
        out: list[dict] = []
        for r in raw_list:
            if len(out) >= limit:
                break
            rid = str(r.get("id", ""))
            if not rid or rid in seen:
                continue
            seen.add(rid)
            out.append(VacancyService._normalize_rabota_serp_item(r))
        return out

    @staticmethod
    def load_vacancies(
        resume_skills: list[str] | None = None,
        resume_positions: list[str] | None = None,
        city: str | None = None,
        desired_position_raw: str | None = None,
        limit: int = 30,
        resume_text: str | None = None,
        level: str | None = None,
    ) -> list[dict]:
        result = VacancyService.load_vacancies_with_meta(
            resume_skills=resume_skills,
            resume_positions=resume_positions,
            city=city,
            desired_position_raw=desired_position_raw,
            limit=limit,
            resume_text=resume_text,
            level=level,
        )
        return result["vacancies"]

    @staticmethod
    def load_vacancies_with_meta(
        resume_skills: list[str] | None = None,
        resume_positions: list[str] | None = None,
        city: str | None = None,
        desired_position_raw: str | None = None,
        limit: int = 30,
        resume_text: str | None = None,
        level: str | None = None,
    ) -> dict[str, Any]:
        skills = resume_skills or []
        positions = resume_positions or []

        hh_vacancies: list[dict] = []
        trudvsem_vacancies: list[dict] = []
        habr_vacancies: list[dict] = []
        rabota_vacancies: list[dict] = []
        # Статусы: "ok" — есть вакансии, "empty" — сервис ответил, но 0, "down" — недоступен
        statuses: dict[str, str] = {}

        try:
            hh_vacancies = VacancyService._fetch_hh_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=limit,
                city=city,
                desired_position_raw=desired_position_raw,
                resume_text=resume_text,
                level=level,
            )
            statuses["HeadHunter"] = "ok" if hh_vacancies else "empty"
        except Exception as exc:
            statuses["HeadHunter"] = "down"
            logger.warning("HH fetch failed: %s", exc)

        try:
            trudvsem_vacancies = VacancyService._fetch_trudvsem_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=limit,
                city=city,
                desired_position_raw=desired_position_raw,
                resume_text=resume_text,
            )
            statuses["Trudvsem"] = "ok" if trudvsem_vacancies else "empty"
        except Exception as exc:
            statuses["Trudvsem"] = "down"
            logger.warning("Trudvsem fetch failed: %s", exc)

        try:
            habr_vacancies = VacancyService._fetch_habr_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=limit,
                desired_position_raw=desired_position_raw,
                resume_text=resume_text,
                level=level,
                city=city,
            )
            statuses["Habr Career"] = "ok" if habr_vacancies else "empty"
        except Exception as exc:
            statuses["Habr Career"] = "down"
            logger.warning("Habr Career fetch failed: %s", exc)

        try:
            rabota_vacancies = VacancyService._fetch_rabota_vacancies(
                resume_skills=skills,
                resume_positions=positions,
                limit=limit,
                city=city,
                desired_position_raw=desired_position_raw,
                resume_text=resume_text,
            )
            statuses["Rabota.ru"] = "ok" if rabota_vacancies else "empty"
        except Exception as exc:
            statuses["Rabota.ru"] = "down"
            logger.warning("Rabota.ru fetch failed: %s", exc)

        merged = VacancyService._deduplicate_vacancies(
            [*hh_vacancies, *trudvsem_vacancies, *habr_vacancies, *rabota_vacancies]
        )

        providers = [name for name, status in statuses.items() if status == "ok"]
        down = [name for name, status in statuses.items() if status == "down"]
        empty = [name for name, status in statuses.items() if status == "empty"]

        reason_parts: list[str] = []
        if down:
            reason_parts.append(f"Недоступны: {', '.join(down)}")
        if empty:
            reason_parts.append(f"Ничего не найдено: {', '.join(empty)}")
        reason = "; ".join(reason_parts) if reason_parts else None

        if merged:
            return {
                "vacancies": merged,
                "provider": "+".join(providers) if providers else "Mixed",
                "fallback_reason": reason,
            }

        if not reason:
            reason = "По вашему запросу ничего не найдено ни в одном из источников"
        return {
            "vacancies": [],
            "provider": None,
            "fallback_reason": reason,
        }

    @staticmethod
    def load_vacancies_profession_broad_with_meta(
        profession_query: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """
        Широкая выборка только по профессии (для блока «что изучить»):
        без города, без фильтра опыта в API и без стека в тексте запроса.
        Отбор по уровню и заголовку выполняется после загрузки (MatchingService).
        """
        q = (profession_query or "").strip() or "разработчик"
        return VacancyService.load_vacancies_with_meta(
            resume_skills=[],
            resume_positions=[],
            city=None,
            desired_position_raw=q,
            limit=limit,
            resume_text=None,
            level=None,
        )