"""
Тестовый датасет для оценки качества ранжирования вакансий.

Каждый тест-кейс содержит:
- resume_text  : текст резюме
- skills       : навыки кандидата (ground truth)
- positions    : должности кандидата
- level        : уровень
- relevant_ids : список id вакансий из пула, которые считаются релевантными
                 (grade ≥ 1). Порядок важен: первый = самый релевантный.

Пул вакансий (VACANCY_POOL) — фиксированный набор из 20 вакансий,
используемый во всех тестах (оффлайн-оценка без обращений к API).
"""

from __future__ import annotations

# ─────────────────────────────────────────────
# Пул вакансий (20 записей)
# ─────────────────────────────────────────────
VACANCY_POOL: list[dict] = [
    {
        "id": "v01",
        "title": "Python Backend Developer",
        "company": "TechSoft",
        "source": "Local",
        "position": "Python Developer",
        "level": "Middle",
        "description": "Разработка backend-сервисов на Python и FastAPI, работа с PostgreSQL, Docker, Git, Linux, REST API.",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Linux", "REST API"],
    },
    {
        "id": "v02",
        "title": "Django Developer",
        "company": "Web Solutions",
        "source": "Local",
        "position": "Django Developer",
        "level": "Junior",
        "description": "Разработка веб-приложений на Django, работа с PostgreSQL, Git, Linux, REST API.",
        "skills": ["Python", "Django", "PostgreSQL", "Git", "Linux", "REST API"],
    },
    {
        "id": "v03",
        "title": "Data Scientist",
        "company": "DataLab",
        "source": "Local",
        "position": "Data Scientist",
        "level": "Middle",
        "description": "Анализ данных, машинное обучение, Pandas, NumPy, scikit-learn, SQL, Python.",
        "skills": ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"],
    },
    {
        "id": "v04",
        "title": "ML Engineer",
        "company": "AI Systems",
        "source": "Local",
        "position": "ML Engineer",
        "level": "Middle",
        "description": "Разработка ML-моделей, PyTorch, TensorFlow, Docker, Python, NLP.",
        "skills": ["Python", "PyTorch", "TensorFlow", "Docker", "NLP"],
    },
    {
        "id": "v05",
        "title": "Frontend Developer",
        "company": "FrontPro",
        "source": "Local",
        "position": "Frontend Developer",
        "level": "Junior",
        "description": "React, TypeScript, JavaScript, HTML, CSS, REST API.",
        "skills": ["React", "TypeScript", "JavaScript", "HTML", "CSS", "REST API"],
    },
    {
        "id": "v06",
        "title": "Fullstack Developer",
        "company": "Digital Team",
        "source": "Local",
        "position": "Fullstack Developer",
        "level": "Middle",
        "description": "React, TypeScript, Python, FastAPI, PostgreSQL, Docker.",
        "skills": ["React", "TypeScript", "Python", "FastAPI", "PostgreSQL", "Docker"],
    },
    {
        "id": "v07",
        "title": "Senior Python Developer",
        "company": "BigCorp",
        "source": "Local",
        "position": "Python Developer",
        "level": "Senior",
        "description": "Архитектура микросервисов на Python, FastAPI, Kafka, Redis, Docker, Kubernetes, PostgreSQL.",
        "skills": ["Python", "FastAPI", "Kafka", "Redis", "Docker", "Kubernetes", "PostgreSQL"],
    },
    {
        "id": "v08",
        "title": "DevOps Engineer",
        "company": "InfraLab",
        "source": "Local",
        "position": "DevOps Engineer",
        "level": "Middle",
        "description": "CI/CD, Docker, Kubernetes, Linux, Nginx, Git, bash.",
        "skills": ["Docker", "Kubernetes", "Linux", "CI/CD", "Nginx", "Git"],
    },
    {
        "id": "v09",
        "title": "Junior Python Developer",
        "company": "StartUp",
        "source": "Local",
        "position": "Python Developer",
        "level": "Junior",
        "description": "Python, Django, PostgreSQL, Git, REST API, HTML.",
        "skills": ["Python", "Django", "PostgreSQL", "Git", "REST API", "HTML"],
    },
    {
        "id": "v10",
        "title": "Data Analyst",
        "company": "Analytics Co",
        "source": "Local",
        "position": "Data Analyst",
        "level": "Junior",
        "description": "SQL, Python, Pandas, Excel, Power BI, визуализация данных.",
        "skills": ["Python", "SQL", "Pandas", "NumPy"],
    },
    {
        "id": "v11",
        "title": "NLP Engineer",
        "company": "LinguaTech",
        "source": "Local",
        "position": "ML Engineer",
        "level": "Middle",
        "description": "NLP, Python, PyTorch, scikit-learn, transformers, REST API.",
        "skills": ["Python", "NLP", "PyTorch", "scikit-learn", "REST API"],
    },
    {
        "id": "v12",
        "title": "React Developer",
        "company": "UIFactory",
        "source": "Local",
        "position": "Frontend Developer",
        "level": "Middle",
        "description": "React, TypeScript, JavaScript, REST API, Git.",
        "skills": ["React", "TypeScript", "JavaScript", "REST API", "Git"],
    },
    {
        "id": "v13",
        "title": "Backend Developer (Flask)",
        "company": "FlaskCo",
        "source": "Local",
        "position": "Python Developer",
        "level": "Junior",
        "description": "Python, Flask, SQLAlchemy, PostgreSQL, REST API, Git.",
        "skills": ["Python", "Flask", "SQLAlchemy", "PostgreSQL", "REST API", "Git"],
    },
    {
        "id": "v14",
        "title": "MLOps Engineer",
        "company": "MLPlatform",
        "source": "Local",
        "position": "ML Engineer",
        "level": "Senior",
        "description": "Python, Docker, Kubernetes, CI/CD, TensorFlow, PyTorch, Kafka.",
        "skills": ["Python", "Docker", "Kubernetes", "CI/CD", "TensorFlow", "PyTorch", "Kafka"],
    },
    {
        "id": "v15",
        "title": "Аналитик данных",
        "company": "DataRu",
        "source": "Local",
        "position": "Data Analyst",
        "level": "Middle",
        "description": "SQL, Python, Pandas, scikit-learn, анализ данных, визуализация.",
        "skills": ["SQL", "Python", "Pandas", "scikit-learn"],
    },
    {
        "id": "v16",
        "title": "iOS Developer",
        "company": "MobileApp",
        "source": "Local",
        "position": "iOS Developer",
        "level": "Middle",
        "description": "Swift, Xcode, UIKit, REST API, Git.",
        "skills": ["Swift", "Git", "REST API"],
    },
    {
        "id": "v17",
        "title": "QA Engineer",
        "company": "TestLab",
        "source": "Local",
        "position": "QA Engineer",
        "level": "Junior",
        "description": "pytest, Python, Selenium, Git, REST API.",
        "skills": ["pytest", "Python", "Git", "REST API"],
    },
    {
        "id": "v18",
        "title": "Python Разработчик (Aiohttp)",
        "company": "AsyncTech",
        "source": "Local",
        "position": "Python Developer",
        "level": "Middle",
        "description": "Python, Aiohttp, PostgreSQL, Redis, Docker, Git.",
        "skills": ["Python", "Aiohttp", "PostgreSQL", "Redis", "Docker", "Git"],
    },
    {
        "id": "v19",
        "title": "Системный администратор",
        "company": "SysAdmin Co",
        "source": "Local",
        "position": "SysAdmin",
        "level": "Middle",
        "description": "Linux, Nginx, Docker, bash, Git, сетевое администрирование.",
        "skills": ["Linux", "Nginx", "Docker", "Git"],
    },
    {
        "id": "v20",
        "title": "Python Developer (Celery + Kafka)",
        "company": "MessageQ",
        "source": "Local",
        "position": "Python Developer",
        "level": "Senior",
        "description": "Python, Django, Celery, Kafka, Redis, PostgreSQL, Docker.",
        "skills": ["Python", "Django", "Celery", "Kafka", "Redis", "PostgreSQL", "Docker"],
    },
]

# ─────────────────────────────────────────────
# Тест-кейсы (15 резюме)
# relevant_ids — id вакансий из VACANCY_POOL,
# считающихся релевантными для данного резюме
# ─────────────────────────────────────────────
TEST_CASES: list[dict] = [
    {
        "id": "tc01",
        "name": "Middle Python Backend",
        "resume_text": (
            "Опыт работы 3 года. Python-разработчик. "
            "Использую Python, FastAPI, PostgreSQL, Docker, Git, Linux, REST API. "
            "Работал над backend-сервисами и микросервисной архитектурой."
        ),
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Linux", "REST API"],
        "positions": ["Python Developer"],
        "level": "Middle",
        "relevant_ids": ["v01", "v07", "v18", "v06", "v13"],
    },
    {
        "id": "tc02",
        "name": "Junior Django",
        "resume_text": (
            "1 год опыта. Разрабатываю веб-приложения на Django и Python. "
            "Работаю с PostgreSQL, Git, Linux, REST API."
        ),
        "skills": ["Python", "Django", "PostgreSQL", "Git", "Linux", "REST API"],
        "positions": ["Django Developer"],
        "level": "Junior",
        "relevant_ids": ["v02", "v09", "v13", "v01"],
    },
    {
        "id": "tc03",
        "name": "Data Scientist",
        "resume_text": (
            "Специалист по анализу данных. Опыт 3 года. "
            "Pandas, NumPy, scikit-learn, Python, SQL. "
            "Машинное обучение, классификация, регрессия."
        ),
        "skills": ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"],
        "positions": ["Data Scientist"],
        "level": "Middle",
        "relevant_ids": ["v03", "v10", "v15", "v11"],
    },
    {
        "id": "tc04",
        "name": "ML Engineer с NLP",
        "resume_text": (
            "Инженер машинного обучения. 4 года опыта. "
            "PyTorch, TensorFlow, NLP, Python, Docker, REST API, scikit-learn."
        ),
        "skills": ["Python", "PyTorch", "TensorFlow", "NLP", "Docker", "REST API", "scikit-learn"],
        "positions": ["ML Engineer"],
        "level": "Middle",
        "relevant_ids": ["v04", "v11", "v14", "v03"],
    },
    {
        "id": "tc05",
        "name": "Frontend React Junior",
        "resume_text": (
            "Frontend-разработчик. 1 год. React, TypeScript, JavaScript, HTML, CSS, REST API."
        ),
        "skills": ["React", "TypeScript", "JavaScript", "HTML", "CSS", "REST API"],
        "positions": ["Frontend Developer"],
        "level": "Junior",
        "relevant_ids": ["v05", "v12"],
    },
    {
        "id": "tc06",
        "name": "Fullstack Python+React",
        "resume_text": (
            "Fullstack-разработчик. 3 года опыта. "
            "Python, FastAPI, React, TypeScript, PostgreSQL, Docker, Git."
        ),
        "skills": ["Python", "FastAPI", "React", "TypeScript", "PostgreSQL", "Docker", "Git"],
        "positions": ["Fullstack Developer"],
        "level": "Middle",
        "relevant_ids": ["v06", "v01", "v12", "v07"],
    },
    {
        "id": "tc07",
        "name": "Senior Python Architect",
        "resume_text": (
            "Старший Python-разработчик. 7 лет опыта. "
            "Архитектура систем, Python, FastAPI, Kafka, Redis, Kubernetes, Docker, PostgreSQL."
        ),
        "skills": ["Python", "FastAPI", "Kafka", "Redis", "Kubernetes", "Docker", "PostgreSQL"],
        "positions": ["Python Developer"],
        "level": "Senior",
        "relevant_ids": ["v07", "v14", "v20", "v01"],
    },
    {
        "id": "tc08",
        "name": "DevOps специалист",
        "resume_text": (
            "DevOps инженер. 3 года. Docker, Kubernetes, CI/CD, Linux, Nginx, Git."
        ),
        "skills": ["Docker", "Kubernetes", "Linux", "CI/CD", "Nginx", "Git"],
        "positions": ["DevOps Engineer"],
        "level": "Middle",
        "relevant_ids": ["v08", "v19", "v14"],
    },
    {
        "id": "tc09",
        "name": "Python + Celery + Kafka",
        "resume_text": (
            "Backend-разработчик. 5 лет. Python, Django, Celery, Kafka, Redis, PostgreSQL, Docker."
        ),
        "skills": ["Python", "Django", "Celery", "Kafka", "Redis", "PostgreSQL", "Docker"],
        "positions": ["Python Developer"],
        "level": "Senior",
        "relevant_ids": ["v20", "v07", "v14", "v02"],
    },
    {
        "id": "tc10",
        "name": "Junior Data Analyst",
        "resume_text": (
            "Начинающий аналитик данных. 1 год. SQL, Python, Pandas, Excel."
        ),
        "skills": ["Python", "SQL", "Pandas"],
        "positions": ["Data Analyst"],
        "level": "Junior",
        "relevant_ids": ["v10", "v15", "v03"],
    },
    {
        "id": "tc11",
        "name": "NLP исследователь",
        "resume_text": (
            "NLP-инженер. 3 года. Python, PyTorch, NLP, scikit-learn, REST API, transformers."
        ),
        "skills": ["Python", "NLP", "PyTorch", "scikit-learn", "REST API"],
        "positions": ["ML Engineer"],
        "level": "Middle",
        "relevant_ids": ["v11", "v04", "v14", "v03"],
    },
    {
        "id": "tc12",
        "name": "Flask + SQLAlchemy",
        "resume_text": (
            "Backend Python разработчик. 2 года. Flask, SQLAlchemy, PostgreSQL, REST API, Git."
        ),
        "skills": ["Python", "Flask", "SQLAlchemy", "PostgreSQL", "REST API", "Git"],
        "positions": ["Python Developer"],
        "level": "Junior",
        "relevant_ids": ["v13", "v09", "v02", "v01"],
    },
    {
        "id": "tc13",
        "name": "Aiohttp разработчик",
        "resume_text": (
            "Python-разработчик. Опыт 4 года. Aiohttp, Redis, PostgreSQL, Docker, Git, Python."
        ),
        "skills": ["Python", "Aiohttp", "Redis", "PostgreSQL", "Docker", "Git"],
        "positions": ["Python Developer"],
        "level": "Middle",
        "relevant_ids": ["v18", "v01", "v07", "v13"],
    },
    {
        "id": "tc14",
        "name": "QA Python автоматизатор",
        "resume_text": (
            "QA инженер. 2 года. Python, pytest, Selenium, Git, REST API."
        ),
        "skills": ["Python", "pytest", "Git", "REST API"],
        "positions": ["QA Engineer"],
        "level": "Junior",
        "relevant_ids": ["v17"],
    },
    {
        "id": "tc15",
        "name": "MLOps инженер",
        "resume_text": (
            "MLOps специалист. 5 лет. Python, Docker, Kubernetes, CI/CD, TensorFlow, PyTorch, Kafka."
        ),
        "skills": ["Python", "Docker", "Kubernetes", "CI/CD", "TensorFlow", "PyTorch", "Kafka"],
        "positions": ["ML Engineer"],
        "level": "Senior",
        "relevant_ids": ["v14", "v07", "v04", "v08"],
    },
]
