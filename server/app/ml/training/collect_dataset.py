"""
Скрипт сбора датасета для обучения моделей.

Скачивает вакансии с HeadHunter API по разным IT-специальностям,
формирует пулы для обучения SBERT и Learning-to-Rank.

Запуск:
    cd server
    python -m app.ml.training.collect_dataset
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import requests

DATA_DIR = Path(__file__).resolve().parents[4] / "data" / "evaluation"
HH_API = "https://api.hh.ru/vacancies"
HEADERS = {"User-Agent": "WorkHunter/1.0 (educational diploma project)"}

# IT-специальности для разнообразного покрытия
SEARCH_QUERIES: list[dict[str, Any]] = [
    {"text": "Python разработчик", "professional_role": 96, "label": "backend"},
    {"text": "Frontend разработчик React", "professional_role": 96, "label": "frontend"},
    {"text": "Fullstack developer", "professional_role": 96, "label": "fullstack"},
    {"text": "Data Scientist machine learning", "professional_role": 96, "label": "data_science"},
    {"text": "DevOps инженер Kubernetes", "professional_role": 96, "label": "devops"},
    {"text": "QA инженер тестировщик", "professional_role": 96, "label": "qa"},
    {"text": "Java разработчик Spring", "professional_role": 96, "label": "java"},
    {"text": "Mobile developer iOS Android", "professional_role": 96, "label": "mobile"},
    {"text": "Data Engineer ETL", "professional_role": 96, "label": "data_engineer"},
    {"text": "Системный аналитик", "professional_role": 96, "label": "analyst"},
    {"text": "Golang developer backend", "professional_role": 96, "label": "golang"},
    {"text": "C# .NET developer", "professional_role": 96, "label": "dotnet"},
    {"text": "информационная безопасность", "professional_role": 96, "label": "security"},
    {"text": "PHP Laravel разработчик", "professional_role": 96, "label": "php"},
    {"text": "Node.js TypeScript backend", "professional_role": 96, "label": "nodejs"},
]


def _clean_html(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _fetch_vacancies(query: dict, per_page: int = 50, pages: int = 2) -> list[dict]:
    """Скачивает вакансии по одному запросу."""
    results: list[dict] = []
    for page in range(pages):
        params = {
            "text": query["text"],
            "per_page": per_page,
            "page": page,
            "only_with_salary": "false",
            "area": 113,  # Россия
        }
        try:
            resp = requests.get(HH_API, params=params, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            items = resp.json().get("items", [])
            results.extend(items)
        except Exception as exc:
            print(f"  [WARN] page={page}: {exc}")
        time.sleep(0.3)  # rate limit
    return results


def _fetch_detail(vacancy_id: str) -> dict | None:
    try:
        resp = requests.get(f"{HH_API}/{vacancy_id}", headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def _normalize_vacancy(item: dict, detail: dict | None, label: str) -> dict:
    snippet = item.get("snippet") or {}
    requirement = _clean_html(snippet.get("requirement") or "")
    responsibility = _clean_html(snippet.get("responsibility") or "")

    description = ""
    key_skills: list[str] = []
    if detail:
        description = _clean_html(detail.get("description", ""))
        key_skills = [s["name"] for s in detail.get("key_skills", []) if s.get("name")]

    full_text = f"{requirement} {responsibility} {description}".strip()

    experience = item.get("experience") or {}
    employer = item.get("employer") or {}
    area = item.get("area") or {}

    return {
        "id": str(item.get("id", "")),
        "title": item.get("name", ""),
        "company": employer.get("name", ""),
        "city": area.get("name", ""),
        "experience": experience.get("name", ""),
        "description": full_text[:3000],
        "key_skills": key_skills,
        "url": item.get("alternate_url", ""),
        "category": label,
    }


def collect_vacancies(max_per_query: int = 50, fetch_details_n: int = 20) -> list[dict]:
    """Собирает вакансии по всем запросам, обогащая детальным описанием."""
    all_vacancies: list[dict] = []
    seen_ids: set[str] = set()

    for q in SEARCH_QUERIES:
        print(f"\n[{q['label']}] Запрос: {q['text']}")
        items = _fetch_vacancies(q, per_page=max_per_query, pages=2)
        print(f"  Получено: {len(items)} вакансий")

        for i, item in enumerate(items):
            vid = str(item.get("id", ""))
            if vid in seen_ids:
                continue
            seen_ids.add(vid)

            detail = None
            if i < fetch_details_n:
                detail = _fetch_detail(vid)
                time.sleep(0.25)

            vac = _normalize_vacancy(item, detail, q["label"])
            if vac["title"] and vac["description"]:
                all_vacancies.append(vac)

        print(f"  Уникальных после дедупликации: {len(all_vacancies)}")

    return all_vacancies


def create_test_resumes() -> list[dict]:
    """Создаёт набор синтетических тестовых резюме разных специальностей."""
    resumes = [
        {
            "id": "resume_01",
            "category": "backend",
            "text": (
                "ФИО: Петров Алексей Сергеевич\nГород: Москва\n"
                "Желаемая должность: Python Backend Developer\n"
                "Опыт работы: 4 года\n\n"
                "Навыки: Python, FastAPI, Django, PostgreSQL, Redis, Docker, Git, "
                "REST API, Celery, SQLAlchemy, pytest, Linux, asyncio, Kafka\n\n"
                "Опыт: Разработка микросервисов на FastAPI, оптимизация SQL-запросов, "
                "проектирование REST API, работа с брокерами сообщений Kafka и RabbitMQ. "
                "Настройка CI/CD pipeline через GitLab CI. Мониторинг через Prometheus и Grafana.\n\n"
                "Образование: Бакалавр, МГТУ им. Баумана, Информатика и вычислительная техника, 2020"
            ),
        },
        {
            "id": "resume_02",
            "category": "frontend",
            "text": (
                "ФИО: Иванова Мария Дмитриевна\nГород: Санкт-Петербург\n"
                "Желаемая должность: Frontend-разработчик\n"
                "Опыт работы: 2 года\n\n"
                "Навыки: JavaScript, TypeScript, React, Next.js, HTML, CSS, SCSS, "
                "Redux, Git, REST API, Webpack, Vite, Figma, Jest\n\n"
                "Опыт: Разработка SPA-приложений на React и TypeScript. "
                "Вёрстка по макетам Figma, адаптивная и кроссбраузерная. "
                "Интеграция с backend через REST API и GraphQL. "
                "Оптимизация производительности, lazy loading, code splitting.\n\n"
                "Образование: Бакалавр, СПбГУ, Программная инженерия, 2022"
            ),
        },
        {
            "id": "resume_03",
            "category": "data_science",
            "text": (
                "ФИО: Козлов Дмитрий Александрович\nГород: Новосибирск\n"
                "Желаемая должность: Data Scientist\n"
                "Опыт работы: 3 года\n\n"
                "Навыки: Python, PyTorch, TensorFlow, scikit-learn, Pandas, NumPy, "
                "NLP, Computer Vision, SQL, Docker, MLflow, Jupyter, Hugging Face, XGBoost\n\n"
                "Опыт: Разработка ML-моделей для задач NLP и Computer Vision. "
                "Fine-tuning BERT для классификации текстов. "
                "Обучение рекомендательных систем на основе collaborative filtering. "
                "A/B тестирование ML-моделей в продакшне. MLOps: деплой моделей через Docker + FastAPI.\n\n"
                "Образование: Магистр, НГУ, Прикладная математика, 2021"
            ),
        },
        {
            "id": "resume_04",
            "category": "devops",
            "text": (
                "ФИО: Смирнов Андрей Викторович\nГород: Екатеринбург\n"
                "Желаемая должность: DevOps Engineer\n"
                "Опыт работы: 5 лет\n\n"
                "Навыки: Linux, Docker, Kubernetes, Terraform, Ansible, CI/CD, "
                "GitLab CI, Jenkins, AWS, PostgreSQL, Nginx, Prometheus, Grafana, Python\n\n"
                "Опыт: Настройка и администрирование Kubernetes кластеров. "
                "Автоматизация инфраструктуры через Terraform и Ansible. "
                "Построение CI/CD pipeline для 15+ микросервисов. "
                "Мониторинг и alerting через Prometheus + Grafana. "
                "Миграция инфраструктуры в AWS.\n\n"
                "Образование: Бакалавр, УрФУ, Информационные технологии, 2019"
            ),
        },
        {
            "id": "resume_05",
            "category": "qa",
            "text": (
                "ФИО: Новикова Елена Игоревна\nГород: Казань\n"
                "Желаемая должность: QA Engineer\n"
                "Опыт работы: 2 года\n\n"
                "Навыки: Python, Selenium, pytest, Postman, SQL, Git, "
                "REST API, Allure, Jenkins, Docker, Jira, TestRail\n\n"
                "Опыт: Автоматизация тестирования web-приложений на Python + Selenium. "
                "Написание автотестов API через pytest и requests. "
                "Ручное тестирование, составление тест-кейсов и баг-репортов. "
                "Интеграция автотестов в CI/CD pipeline Jenkins.\n\n"
                "Образование: Бакалавр, КФУ, Прикладная информатика, 2022"
            ),
        },
        {
            "id": "resume_06",
            "category": "fullstack",
            "text": (
                "ФИО: Волков Кирилл Олегович\nГород: Воронеж\n"
                "Желаемая должность: Fullstack Developer\n"
                "Опыт работы: 3 года\n\n"
                "Навыки: Python, JavaScript, TypeScript, React, Django, FastAPI, "
                "PostgreSQL, MongoDB, Docker, Git, REST API, Redux, Node.js\n\n"
                "Опыт: Разработка fullstack-приложений: React-фронтенд + Django/FastAPI-бэкенд. "
                "Проектирование баз данных PostgreSQL и MongoDB. "
                "Деплой через Docker Compose. "
                "Разработка внутренних CRM и dashboard систем.\n\n"
                "Образование: Бакалавр, ВГТУ, Программная инженерия, 2021"
            ),
        },
        {
            "id": "resume_07",
            "category": "mobile",
            "text": (
                "ФИО: Белова Анна Сергеевна\nГород: Москва\n"
                "Желаемая должность: iOS Developer\n"
                "Опыт работы: 3 года\n\n"
                "Навыки: Swift, SwiftUI, UIKit, Xcode, CoreData, REST API, "
                "Git, Alamofire, Combine, MVVM, CocoaPods, SPM, Firebase\n\n"
                "Опыт: Разработка iOS-приложений на Swift с использованием UIKit и SwiftUI. "
                "Интеграция с REST API, push-уведомления через Firebase. "
                "Публикация приложений в App Store. "
                "Работа с CoreData для локального хранения.\n\n"
                "Образование: Бакалавр, МГУ, Компьютерные науки, 2021"
            ),
        },
        {
            "id": "resume_08",
            "category": "analyst",
            "text": (
                "ФИО: Морозов Игорь Петрович\nГород: Москва\n"
                "Желаемая должность: Системный аналитик\n"
                "Опыт работы: 4 года\n\n"
                "Навыки: UML, BPMN, SQL, Jira, Confluence, REST API, "
                "Swagger, Postman, Python, Excel, Visio, Agile, Scrum\n\n"
                "Опыт: Сбор и формализация бизнес-требований. "
                "Проектирование интеграционных API (REST, SOAP). "
                "Написание ТЗ и спецификаций. Моделирование бизнес-процессов в BPMN. "
                "Участие в Agile-командах в роли аналитика.\n\n"
                "Образование: Магистр, НИУ ВШЭ, Бизнес-информатика, 2020"
            ),
        },
    ]

    return resumes


def auto_label_relevance(
    resumes: list[dict], vacancies: list[dict]
) -> list[dict]:
    """
    Автоматическая разметка релевантности пар резюме-вакансия.

    Стратегия:
    - Positive (1): вакансия той же категории, что и резюме
    - Hard negative (0): вакансия другой категории
    - Для SBERT contrastive learning: positive pairs + negative pairs
    """
    from app.ml.resume_analyzer import ResumeAnalyzer

    labels: list[dict] = []

    for resume in resumes:
        resume_skills = set(ResumeAnalyzer.extract_skills(resume["text"]))
        resume_cat = resume["category"]

        for vac in vacancies:
            vac_skills = set(vac.get("key_skills", []))
            vac_cat = vac.get("category", "")

            # Совпадение навыков
            if vac_skills:
                skill_overlap = len(resume_skills & vac_skills) / max(len(vac_skills), 1)
            else:
                skill_overlap = 0.0

            # Категория совпадает → base relevance
            category_match = 1 if resume_cat == vac_cat else 0

            # Финальная метка: 2 = highly relevant, 1 = somewhat, 0 = not
            if category_match and skill_overlap >= 0.3:
                relevance = 2
            elif category_match or skill_overlap >= 0.2:
                relevance = 1
            else:
                relevance = 0

            labels.append({
                "resume_id": resume["id"],
                "vacancy_id": vac["id"],
                "relevance": relevance,
                "category_match": category_match,
                "skill_overlap": round(skill_overlap, 4),
            })

    return labels


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("  WorkHunter: Сбор датасета для обучения")
    print("=" * 60)

    # 1. Собираем вакансии
    print("\n[1/4] Скачивание вакансий с HeadHunter API...")
    vacancies = collect_vacancies(max_per_query=50, fetch_details_n=15)
    print(f"\nИтого: {len(vacancies)} уникальных вакансий")

    vac_path = DATA_DIR / "vacancies_pool.json"
    with open(vac_path, "w", encoding="utf-8") as f:
        json.dump(vacancies, f, ensure_ascii=False, indent=2)
    print(f"Сохранено: {vac_path}")

    # Статистика по категориям
    from collections import Counter
    cats = Counter(v["category"] for v in vacancies)
    for cat, cnt in cats.most_common():
        print(f"  {cat}: {cnt}")

    # 2. Создаём тестовые резюме
    print("\n[2/4] Создание тестовых резюме...")
    resumes = create_test_resumes()
    for r in resumes:
        path = DATA_DIR / "test_resumes" / f"{r['id']}.txt"
        path.write_text(r["text"], encoding="utf-8")
    resumes_meta_path = DATA_DIR / "test_resumes_meta.json"
    with open(resumes_meta_path, "w", encoding="utf-8") as f:
        json.dump(resumes, f, ensure_ascii=False, indent=2)
    print(f"Создано {len(resumes)} резюме в {DATA_DIR / 'test_resumes'}")

    # 3. Автоматическая разметка
    print("\n[3/4] Разметка пар резюме-вакансия...")
    labels = auto_label_relevance(resumes, vacancies)
    labels_path = DATA_DIR / "relevance_labels.json"
    with open(labels_path, "w", encoding="utf-8") as f:
        json.dump(labels, f, ensure_ascii=False, indent=2)

    rel_counts = Counter(l["relevance"] for l in labels)
    print(f"Всего пар: {len(labels)}")
    print(f"  Relevance 0 (not relevant): {rel_counts[0]}")
    print(f"  Relevance 1 (somewhat):     {rel_counts[1]}")
    print(f"  Relevance 2 (highly):       {rel_counts[2]}")

    # 4. Формируем training pairs для SBERT
    print("\n[4/4] Формирование training pairs для SBERT...")
    vac_by_id = {v["id"]: v for v in vacancies}
    training_pairs: list[dict] = []

    for label in labels:
        if label["relevance"] >= 1:
            resume = next((r for r in resumes if r["id"] == label["resume_id"]), None)
            vac = vac_by_id.get(label["vacancy_id"])
            if resume and vac:
                training_pairs.append({
                    "resume_text": resume["text"][:1500],
                    "vacancy_text": f"{vac['title']}. {vac['description'][:1000]}",
                    "label": 1.0 if label["relevance"] == 2 else 0.5,
                })

    # Добавляем negative pairs (сбалансировано)
    import random
    random.seed(42)
    neg_labels = [l for l in labels if l["relevance"] == 0]
    neg_sample = random.sample(neg_labels, min(len(training_pairs), len(neg_labels)))
    for label in neg_sample:
        resume = next((r for r in resumes if r["id"] == label["resume_id"]), None)
        vac = vac_by_id.get(label["vacancy_id"])
        if resume and vac:
            training_pairs.append({
                "resume_text": resume["text"][:1500],
                "vacancy_text": f"{vac['title']}. {vac['description'][:1000]}",
                "label": 0.0,
            })

    random.shuffle(training_pairs)
    pairs_path = DATA_DIR / "sbert_training_pairs.json"
    with open(pairs_path, "w", encoding="utf-8") as f:
        json.dump(training_pairs, f, ensure_ascii=False, indent=2)
    print(f"Training pairs: {len(training_pairs)} (pos + neg)")
    print(f"Сохранено: {pairs_path}")

    print("\n" + "=" * 60)
    print("  Датасет собран успешно!")
    print("=" * 60)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    main()
