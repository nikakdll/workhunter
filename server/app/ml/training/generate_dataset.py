"""
Генерация обучающего датасета для SBERT и Learning-to-Rank.

Создаёт реалистичные пары резюме-вакансия на основе:
- 8 тестовых резюме разных IT-специальностей
- 500+ синтетических вакансий с реалистичными описаниями

Для дипломной работы: этот подход обеспечивает воспроизводимость эксперимента
и контролируемое распределение классов релевантности.

Запуск:
    cd server
    python -m app.ml.training.generate_dataset
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).resolve().parents[4] / "data" / "evaluation"
SEED = 42

# ─── Шаблоны вакансий по категориям ──────────────────────────────────────────

VACANCY_TEMPLATES: dict[str, list[dict]] = {
    "backend": [
        {
            "titles": [
                "Python Backend Developer", "Backend-разработчик (Python)",
                "Senior Python Developer", "Middle Python Developer",
                "Python Developer (FastAPI/Django)", "Разработчик Python",
                "Backend Engineer", "Серверный разработчик Python",
                "Python-разработчик в финтех", "Python Developer (микросервисы)",
            ],
            "skills_pool": [
                "Python", "FastAPI", "Django", "Flask", "PostgreSQL", "Redis",
                "Docker", "Git", "REST API", "Celery", "SQLAlchemy", "pytest",
                "Linux", "asyncio", "Kafka", "RabbitMQ", "MongoDB", "CI/CD",
                "Kubernetes", "gRPC", "Nginx", "Pydantic", "Aiohttp",
            ],
            "descriptions": [
                "Разработка и поддержка серверной части веб-приложений на Python. "
                "Проектирование REST API, работа с базами данных PostgreSQL. "
                "Оптимизация производительности и масштабирование сервисов.",
                "Разработка микросервисной архитектуры на FastAPI. "
                "Интеграция с внешними системами через REST и gRPC. "
                "Покрытие кода юнит и интеграционными тестами.",
                "Проектирование и реализация высоконагруженных backend-сервисов. "
                "Работа с очередями сообщений Kafka/RabbitMQ. "
                "Мониторинг и отладка production-систем.",
            ],
        },
    ],
    "frontend": [
        {
            "titles": [
                "Frontend-разработчик (React)", "React Developer",
                "Senior Frontend Developer", "Middle Frontend Developer",
                "Frontend Engineer", "UI-разработчик (React/TypeScript)",
                "Фронтенд-разработчик", "JavaScript Developer",
                "React/Next.js Developer", "Vue.js Developer",
            ],
            "skills_pool": [
                "JavaScript", "TypeScript", "React", "Vue", "Angular",
                "Next.js", "HTML", "CSS", "SCSS", "Redux", "Git",
                "REST API", "Webpack", "Vite", "Figma", "Jest",
                "Node.js", "GraphQL", "Tailwind CSS", "Storybook",
            ],
            "descriptions": [
                "Разработка пользовательского интерфейса на React и TypeScript. "
                "Вёрстка адаптивных интерфейсов по макетам Figma. "
                "Интеграция с backend через REST API.",
                "Создание SPA-приложений с использованием React/Next.js. "
                "Оптимизация производительности фронтенда: lazy loading, code splitting. "
                "Написание юнит-тестов на Jest и React Testing Library.",
                "Разработка компонентной библиотеки на React + TypeScript. "
                "Работа с state management (Redux, MobX, Zustand). "
                "Кроссбраузерная и адаптивная вёрстка.",
            ],
        },
    ],
    "data_science": [
        {
            "titles": [
                "Data Scientist", "ML Engineer", "Machine Learning Engineer",
                "Senior Data Scientist", "NLP Engineer", "AI Developer",
                "Deep Learning Engineer", "Инженер машинного обучения",
                "Computer Vision Engineer", "Data Scientist (NLP)",
            ],
            "skills_pool": [
                "Python", "PyTorch", "TensorFlow", "scikit-learn", "Pandas",
                "NumPy", "NLP", "Computer Vision", "SQL", "Docker",
                "MLflow", "Hugging Face", "XGBoost", "Keras", "BERT",
                "Airflow", "Spark", "LLM", "Git", "Linux",
            ],
            "descriptions": [
                "Разработка и обучение ML-моделей для задач классификации и регрессии. "
                "Работа с данными: EDA, feature engineering, предобработка. "
                "Деплой моделей в production через Docker и FastAPI.",
                "Fine-tuning трансформерных моделей для задач NLP. "
                "Разработка рекомендательных систем. "
                "A/B тестирование ML-моделей, мониторинг метрик качества.",
                "Обучение моделей компьютерного зрения (object detection, segmentation). "
                "Работа с большими датасетами, распределённое обучение. "
                "Исследование SOTA-подходов и их адаптация под бизнес-задачи.",
            ],
        },
    ],
    "devops": [
        {
            "titles": [
                "DevOps Engineer", "DevOps-инженер", "SRE Engineer",
                "Infrastructure Engineer", "Cloud Engineer",
                "Platform Engineer", "Site Reliability Engineer",
                "Системный инженер DevOps", "DevOps Engineer (Kubernetes)",
                "Senior DevOps Engineer",
            ],
            "skills_pool": [
                "Linux", "Docker", "Kubernetes", "Terraform", "Ansible",
                "CI/CD", "Jenkins", "GitLab CI", "AWS", "PostgreSQL",
                "Nginx", "Prometheus", "Grafana", "Python", "Bash",
                "Helm", "ArgoCD", "ELK Stack", "Git", "VMware",
            ],
            "descriptions": [
                "Настройка и администрирование Kubernetes кластеров. "
                "Автоматизация инфраструктуры через Infrastructure as Code. "
                "Мониторинг и alerting production-систем.",
                "Построение CI/CD pipeline для микросервисной архитектуры. "
                "Управление облачной инфраструктурой (AWS/GCP). "
                "Оптимизация затрат на инфраструктуру.",
                "Обеспечение отказоустойчивости и масштабирования сервисов. "
                "Автоматизация рутинных операций через Python/Bash скрипты. "
                "Настройка централизованного логирования (ELK Stack).",
            ],
        },
    ],
    "qa": [
        {
            "titles": [
                "QA Engineer", "QA-инженер", "Тестировщик",
                "Automation QA Engineer", "Senior QA Engineer",
                "Manual QA", "QA Automation (Python)",
                "Инженер по тестированию", "SDET", "QA Lead",
            ],
            "skills_pool": [
                "Python", "Selenium", "pytest", "Postman", "SQL", "Git",
                "REST API", "Allure", "Jenkins", "Docker", "Jira",
                "TestRail", "Cypress", "API testing", "Playwright",
                "Java", "JUnit", "CI/CD", "Charles", "Fiddler",
            ],
            "descriptions": [
                "Автоматизация тестирования web-приложений на Python и Selenium. "
                "Написание и поддержка автотестов API через pytest и requests. "
                "Участие в code review автотестов.",
                "Ручное и автоматизированное тестирование. "
                "Составление тест-кейсов, тест-планов и баг-репортов. "
                "Интеграция автотестов в CI/CD pipeline.",
                "Тестирование REST API через Postman и автотесты. "
                "Нагрузочное тестирование (JMeter, k6). "
                "Анализ требований и создание тестовой документации.",
            ],
        },
    ],
    "fullstack": [
        {
            "titles": [
                "Fullstack Developer", "Fullstack-разработчик",
                "Full-stack Developer (React + Python)",
                "Fullstack Engineer", "Web Developer (Fullstack)",
                "Разработчик полного стека", "Senior Fullstack Developer",
                "Fullstack Developer (Node.js + React)",
                "Fullstack Python Developer", "Middle Fullstack Developer",
            ],
            "skills_pool": [
                "Python", "JavaScript", "TypeScript", "React", "Django",
                "FastAPI", "PostgreSQL", "MongoDB", "Docker", "Git",
                "REST API", "Redux", "Node.js", "HTML", "CSS",
                "Redis", "Nginx", "Linux", "Vue", "Next.js",
            ],
            "descriptions": [
                "Разработка веб-приложений full-cycle: от frontend до backend. "
                "Проектирование и реализация REST API. "
                "Работа с реляционными и NoSQL базами данных.",
                "Разработка SPA на React + backend на Django/FastAPI. "
                "Деплой через Docker Compose. "
                "Участие в проектировании архитектуры продукта.",
                "Создание внутренних инструментов и CRM-систем. "
                "Поддержка и развитие существующих проектов. "
                "Оптимизация производительности frontend и backend.",
            ],
        },
    ],
    "mobile": [
        {
            "titles": [
                "iOS Developer", "Android Developer",
                "Mobile Developer", "Мобильный разработчик",
                "Swift Developer", "Kotlin Developer",
                "React Native Developer", "Flutter Developer",
                "Senior iOS Developer", "Middle Android Developer",
            ],
            "skills_pool": [
                "Swift", "Kotlin", "React Native", "Flutter", "Dart",
                "Xcode", "Android Studio", "REST API", "Git", "Firebase",
                "CoreData", "Room", "MVVM", "MVP", "UIKit", "SwiftUI",
                "Jetpack Compose", "CocoaPods", "Gradle", "CI/CD",
            ],
            "descriptions": [
                "Разработка мобильных приложений для iOS на Swift. "
                "Архитектура MVVM/VIPER. Работа с CoreData и REST API. "
                "Публикация в App Store.",
                "Разработка Android-приложений на Kotlin. "
                "Использование Jetpack Compose для современного UI. "
                "Интеграция с Firebase, push-уведомления.",
                "Кроссплатформенная разработка на React Native / Flutter. "
                "Оптимизация производительности мобильных приложений. "
                "Работа с нативными модулями.",
            ],
        },
    ],
    "analyst": [
        {
            "titles": [
                "Системный аналитик", "Бизнес-аналитик",
                "System Analyst", "Business Analyst",
                "IT-аналитик", "Аналитик требований",
                "Product Analyst", "Senior системный аналитик",
                "Технический аналитик", "Аналитик BI",
            ],
            "skills_pool": [
                "UML", "BPMN", "SQL", "Jira", "Confluence", "REST API",
                "Swagger", "Postman", "Python", "Excel", "Visio",
                "Agile", "Scrum", "Figma", "Miro", "Power BI",
                "Tableau", "SOAP", "Kafka", "Grafana",
            ],
            "descriptions": [
                "Сбор и анализ бизнес-требований от заказчиков. "
                "Составление ТЗ, user stories и спецификаций. "
                "Моделирование бизнес-процессов в BPMN и UML.",
                "Проектирование интеграционных API (REST, SOAP). "
                "Описание контрактов в Swagger/OpenAPI. "
                "Взаимодействие с командой разработки в Agile-процессах.",
                "Анализ данных, построение дашбордов в BI-инструментах. "
                "Формализация требований к системам обработки данных. "
                "Документирование архитектуры решений.",
            ],
        },
    ],
}

COMPANIES = [
    "Яндекс", "VK", "Сбер", "Тинькофф", "Ozon", "Wildberries", "МТС",
    "Avito", "Kaspersky", "JetBrains", "Positive Technologies", "EPAM",
    "Luxoft", "SberTech", "ДомКлик", "2GIS", "Ростелеком", "Acronis",
    "Selectel", "Lamoda", "Skillbox", "FinTech Solutions", "DataArt",
    "Innotech", "Itiviti", "Align Technology", "X5 Tech", "Рунити",
    "CloudTech", "AI Systems", "Digital Solutions", "МегаФон",
]

LEVELS = [
    "Нет опыта", "От 1 года до 3 лет", "От 3 до 6 лет", "Более 6 лет",
]

CITIES = ["Москва", "Санкт-Петербург", "Екатеринбург", "Новосибирск",
          "Казань", "Воронеж", "Краснодар", "Нижний Новгород"]


def generate_vacancies(n_per_category: int = 65) -> list[dict]:
    """Генерирует пул вакансий с реалистичными текстами."""
    random.seed(SEED)
    vacancies: list[dict] = []
    vid = 1

    for category, templates in VACANCY_TEMPLATES.items():
        for _ in range(n_per_category):
            tpl = random.choice(templates)
            title = random.choice(tpl["titles"])
            n_skills = random.randint(4, 10)
            skills = random.sample(tpl["skills_pool"], min(n_skills, len(tpl["skills_pool"])))
            desc = random.choice(tpl["descriptions"])
            company = random.choice(COMPANIES)
            level = random.choice(LEVELS)
            city = random.choice(CITIES)

            # Добавляем навыки в описание для более богатого текста
            skills_text = ", ".join(skills[:6])
            full_desc = f"{desc} Требуемый стек: {skills_text}."

            vacancies.append({
                "id": f"hh_{vid:04d}",
                "title": title,
                "company": company,
                "city": city,
                "experience": level,
                "description": full_desc,
                "key_skills": skills,
                "url": f"https://hh.ru/vacancy/{1000000 + vid}",
                "category": category,
            })
            vid += 1

    random.shuffle(vacancies)
    return vacancies


def compute_relevance(resume: dict, vacancy: dict) -> dict:
    """Вычисляет грaded relevance для пары резюме-вакансия."""
    resume_cat = resume["category"]
    vac_cat = vacancy["category"]

    resume_text_lower = resume["text"].lower()
    vac_skills = [s.lower() for s in vacancy.get("key_skills", [])]

    # Skill overlap
    matched = sum(1 for s in vac_skills if s in resume_text_lower)
    skill_overlap = matched / max(len(vac_skills), 1)

    # Category match
    cat_match = resume_cat == vac_cat

    # Related categories (частичное совпадение)
    RELATED = {
        "backend": {"fullstack", "data_engineer"},
        "frontend": {"fullstack"},
        "fullstack": {"backend", "frontend"},
        "data_science": {"data_engineer", "backend"},
        "data_engineer": {"data_science", "backend"},
        "devops": {"backend"},
        "qa": set(),
        "mobile": {"frontend"},
        "analyst": set(),
    }
    cat_related = vac_cat in RELATED.get(resume_cat, set())

    # Graded relevance
    if cat_match and skill_overlap >= 0.3:
        relevance = 2  # highly relevant
    elif cat_match and skill_overlap >= 0.1:
        relevance = 2
    elif cat_match:
        relevance = 1
    elif cat_related and skill_overlap >= 0.2:
        relevance = 1  # somewhat relevant
    else:
        relevance = 0  # not relevant

    return {
        "resume_id": resume["id"],
        "vacancy_id": vacancy["id"],
        "relevance": relevance,
        "category_match": int(cat_match),
        "category_related": int(cat_related),
        "skill_overlap": round(skill_overlap, 4),
    }


def create_training_pairs(
    resumes: list[dict],
    vacancies: list[dict],
    labels: list[dict],
) -> list[dict]:
    """Формирует сбалансированные training pairs для SBERT."""
    random.seed(SEED)
    vac_by_id = {v["id"]: v for v in vacancies}
    resume_by_id = {r["id"]: r for r in resumes}

    positives = [l for l in labels if l["relevance"] >= 1]
    negatives = [l for l in labels if l["relevance"] == 0]

    # Сэмплируем negatives для баланса (2:1 neg:pos)
    neg_sample = random.sample(negatives, min(len(positives) * 2, len(negatives)))

    pairs: list[dict] = []

    for label in positives + neg_sample:
        resume = resume_by_id.get(label["resume_id"])
        vac = vac_by_id.get(label["vacancy_id"])
        if not resume or not vac:
            continue

        score = 1.0 if label["relevance"] == 2 else (0.5 if label["relevance"] == 1 else 0.0)

        pairs.append({
            "resume_text": resume["text"][:1500],
            "vacancy_text": f"{vac['title']}. {vac['description'][:1000]}",
            "label": score,
            "resume_id": resume["id"],
            "vacancy_id": vac["id"],
        })

    random.shuffle(pairs)
    return pairs


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "test_resumes").mkdir(exist_ok=True)

    print("=" * 60)
    print("  WorkHunter: Генерация обучающего датасета")
    print("=" * 60)

    # 1. Загрузка резюме (используем уже созданные collect_dataset)
    print("\n[1/4] Загрузка тестовых резюме...")
    from app.ml.training.collect_dataset import create_test_resumes
    resumes = create_test_resumes()
    for r in resumes:
        path = DATA_DIR / "test_resumes" / f"{r['id']}.txt"
        path.write_text(r["text"], encoding="utf-8")
    with open(DATA_DIR / "test_resumes_meta.json", "w", encoding="utf-8") as f:
        json.dump(resumes, f, ensure_ascii=False, indent=2)
    print(f"  {len(resumes)} резюме")

    # 2. Генерация вакансий
    print("\n[2/4] Генерация вакансий...")
    vacancies = generate_vacancies(n_per_category=65)
    with open(DATA_DIR / "vacancies_pool.json", "w", encoding="utf-8") as f:
        json.dump(vacancies, f, ensure_ascii=False, indent=2)
    print(f"  {len(vacancies)} вакансий")
    cats = Counter(v["category"] for v in vacancies)
    for cat, cnt in cats.most_common():
        print(f"    {cat}: {cnt}")

    # 3. Разметка
    print("\n[3/4] Разметка релевантности...")
    labels: list[dict] = []
    for resume in resumes:
        for vac in vacancies:
            labels.append(compute_relevance(resume, vac))

    with open(DATA_DIR / "relevance_labels.json", "w", encoding="utf-8") as f:
        json.dump(labels, f, ensure_ascii=False, indent=2)

    rel_counts = Counter(l["relevance"] for l in labels)
    print(f"  Всего пар: {len(labels)}")
    for rel in sorted(rel_counts.keys()):
        print(f"    Relevance {rel}: {rel_counts[rel]}")

    # 4. Training pairs
    print("\n[4/4] Формирование training pairs для SBERT...")
    pairs = create_training_pairs(resumes, vacancies, labels)
    with open(DATA_DIR / "sbert_training_pairs.json", "w", encoding="utf-8") as f:
        json.dump(pairs, f, ensure_ascii=False, indent=2)

    pair_labels = Counter(p["label"] for p in pairs)
    print(f"  Training pairs: {len(pairs)}")
    for lbl in sorted(pair_labels.keys(), reverse=True):
        print(f"    Label {lbl}: {pair_labels[lbl]}")

    print("\n" + "=" * 60)
    print("  Датасет готов!")
    print(f"  Директория: {DATA_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    main()
