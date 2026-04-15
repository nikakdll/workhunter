# WorkHunter — Интеллектуальная система подбора вакансий

Дипломный проект: **Разработка компонентов информационной системы поддержки трудоустройства**

Система анализирует загруженное резюме, извлекает навыки, опыт и должность кандидата, затем ищет подходящие вакансии через API (HeadHunter, Trudvsem) и ранжирует их с помощью гибридного алгоритма на основе дообученной SBERT-модели.

## Архитектура

```
Client (React + TypeScript)
    ↓ HTTP/REST
Server (FastAPI + Python)
    ├── Парсинг резюме (PDF/DOCX/TXT)
    ├── NER (Natasha) — извлечение сущностей
    ├── Skill Extraction (regex + словари)
    ├── Role Classification (BERT embeddings)
    ├── Поиск вакансий (HH API + Trudvsem API)
    └── Гибридное ранжирование
         ├── Fine-tuned SBERT (semantic similarity)
         ├── Skill overlap
         ├── Position match
         └── Level match (с обученными весами)
```

## ML-компоненты

| Компонента | Описание | Файл |
|---|---|---|
| **Fine-tuned SBERT** | Дообученная `paraphrase-multilingual-MiniLM-L12-v2` на парах резюме-вакансия (contrastive learning) | `server/app/ml/training/train_sbert.py` |
| **Learning-to-Rank** | Обученные веса гибридной формулы (LogisticRegression) | `server/app/ml/training/train_ranker.py` |
| **Role Classifier** | Классификация IT-роли по BERT-эмбеддингам | `server/app/ml/role_classifier.py` |
| **NER** | Извлечение сущностей (Natasha NER) | `server/app/ml/ner_extractor.py` |

## Быстрый старт

### Требования

- Python 3.10+
- Node.js 18+

### Backend

```bash
cd server
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
pip install sentence-transformers torch accelerate datasets pytest

# Генерация датасета и обучение моделей
python -m app.ml.training.generate_dataset
python -m app.ml.training.train_sbert
python -m app.ml.training.train_ranker

# Запуск сервера
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd client
npm install
npm run dev
```

Приложение будет доступно на `http://localhost:5173`

### Запуск тестов

```bash
cd server
python -m pytest tests/ -v
```

## Структура проекта

```
WorkHunter/
├── README.md
├── .gitignore
├── requirements.txt
├── notebooks/                     # Исследовательская часть
│   ├── 01_dataset_analysis.ipynb
│   ├── 02_sbert_finetuning.ipynb
│   ├── 03_ranking_experiments.ipynb
│   └── 04_ablation_study.ipynb
├── data/
│   └── evaluation/                # Датасет для обучения и оценки
│       ├── vacancies_pool.json    # 520 вакансий
│       ├── test_resumes/          # 8 тестовых резюме
│       ├── relevance_labels.json  # Разметка пар
│       └── sbert_training_pairs.json
├── server/
│   ├── app/
│   │   ├── api/resume.py          # REST API endpoint
│   │   ├── ml/
│   │   │   ├── resume_analyzer.py # Парсинг резюме
│   │   │   ├── ner_extractor.py   # NER (Natasha)
│   │   │   ├── role_classifier.py # ML-классификатор ролей
│   │   │   ├── skill_dictionary.py
│   │   │   ├── position_dictionary.py
│   │   │   └── training/
│   │   │       ├── collect_dataset.py
│   │   │       ├── generate_dataset.py
│   │   │       ├── train_sbert.py
│   │   │       └── train_ranker.py
│   │   └── services/
│   │       ├── embedding_service.py  # SBERT / TF-IDF
│   │       ├── matching_service.py   # Гибридное ранжирование
│   │       └── vacancy_service.py    # HH + Trudvsem API
│   ├── models/                    # Сохранённые модели
│   │   ├── sbert_finetuned/
│   │   └── ranker_weights.json
│   ├── evaluation/                # Offline evaluation
│   └── tests/                     # Unit-тесты (57 тестов)
└── client/                        # React frontend
    └── src/
        ├── App.tsx
        ├── AboutPage.tsx
        └── TemplatePage.tsx
```

## Эксперименты и результаты

Подробные результаты экспериментов — в Jupyter notebooks (`notebooks/`):

- **01_dataset_analysis** — EDA, распределение навыков и категорий
- **02_sbert_finetuning** — процесс дообучения, сравнение base vs fine-tuned
- **03_ranking_experiments** — сравнение 5 подходов (BM25, TF-IDF, SBERT generic, SBERT fine-tuned, Hybrid)
- **04_ablation_study** — вклад каждой компоненты, learned vs hardcoded weights

## Технологический стек

**Backend:** Python, FastAPI, sentence-transformers, scikit-learn, Natasha, PyTorch

**Frontend:** React, TypeScript, Vite, Axios

**ML:** SBERT (fine-tuned), TF-IDF, Cosine Similarity, LogisticRegression (L2R)

**API:** HeadHunter API, Trudvsem API
