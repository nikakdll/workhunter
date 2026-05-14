# WorkHunter — интеллектуальная система подбора вакансий

Дипломный проект: **разработка компонентов информационной системы поддержки трудоустройства**.

Система принимает резюме (PDF, DOCX, TXT), извлекает навыки, опыт, уровень, город, желаемую должность; агрегирует вакансии из нескольких источников; ранжирует их гибридным алгоритмом (семантика SBERT + согласование навыков + должность + уровень + геолокация); формирует выдачу с балансировкой по источникам и блок «что изучить» по отдельной рыночной выборке.

## Архитектура

```
Client (React + TypeScript, Vite)
    ↓ HTTP/REST (в Docker — nginx прокси на backend)
Server (FastAPI + Python)
    ├── Парсинг резюме (PDF / DOCX / TXT)
    ├── Извлечение навыков (словари + эвристики; нормализация через SBERT)
    ├── Классификация IT-роли (эмбеддинги SBERT, top-k)
    ├── Поиск вакансий:
    │     • HeadHunter (api.hh.ru; опционально OAuth2 application token)
    │     • «Работа России» / opendata.trudvsem.ru
    │     • Habr Career (JSON API)
    │     • Rabota.ru (HTML: выдача + страница вакансии, без официального API)
    ├── Извлечение навыков из текста вакансий (словари + эвристики)
    └── Гибридное ранжирование
            • семантическое сходство (короткий профиль резюме ↔ текст вакансии)
            • совпадение навыков (SBERT / SkillMatcher)
            • соответствие должностного названия
            • соответствие уровня (junior / middle / senior …)
            • бонус города / удалёнки (учитывается при дефолтных весах; см. ниже)
```

После ранжирования отбрасываются вакансии с **итоговой релевантностью ниже 30%**. Для экрана пользователя до **18** карточек отбираются с **чередованием источников** (равномерное представление HeadHunter, Trudvsem, Habr Career, Rabota.ru), затем список снова сортируется по убыванию `relevance`.

Рекомендации навыков («что изучить»): отдельный запрос вакансий только по **широкой профессии** (`profession_query`: желаемая должность → ML-роль → первая позиция из опыта → запасной запрос «разработчик»), до 50 вакансий, ранжирование и приоритизация под рынок; если рекомендаций нет — fallback по уже отобранной выдаче пользователя.

## Источники вакансий и интеграция

| Источник        | Способ доступа |
|-----------------|----------------|
| HeadHunter      | Публичный API `api.hh.ru`. При заданных `HH_CLIENT_ID` и `HH_CLIENT_SECRET` — OAuth2 `client_credentials` и заголовок `Authorization: Bearer …`. Иначе — запросы с обязательным `User-Agent` (`HH_USER_AGENT` или значение по умолчанию). |
| Trudvsem        | Open Data API вакансий. |
| Habr Career     | JSON API карьерного портала. |
| Rabota.ru       | Загрузка HTML страницы поиска и полного описания вакансии; парсинг (зависимость от вёрстки сайта). |

Отказы источников обрабатываются по отдельности: остальные данные сохраняются; в ответе API передаются метаданные (`vacancies_provider`, `fallback_reason`).

## Ранжирование и веса

Итоговая релевантность — взвешенная сумма компонентов (значения в `score_breakdown` — в процентах для отображения).

- Если в `server/models/ranker_weights.json` задан массив **`normalized_weights` из 4 элементов**, используются только слагаемые: семантика, навыки, должность, уровень (как при обучении ранжировщика).
- Иначе используются **встроенные пять весов**: `0.45` (семантика), `0.25` (навыки), `0.10` (должность), `0.05` (уровень), `0.15` (город / удалёнка).

Подробности обучения и метрики — в `notebooks/` и в `server/models/ranker_weights.json`.

## Эмбеддинги (EmbeddingService)

1. Локальная **дообученная** SBERT в `server/models/sbert_finetuned/` (если есть `config_sentence_transformers.json`).
2. Иначе — базовая **paraphrase-multilingual-MiniLM-L12-v2**.
3. При ошибке загрузки — **TF-IDF + косинус** (ограниченное качество, без сетки).

## REST API (основные маршруты)

Публичные маршруты: регистрация и вход выдают **access JWT** и ставят httpOnly **refresh cookie** (path `/auth`). Избранное хранится в таблице `favorite_vacancies`.

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/auth/register` | Регистрация (username, email, password) |
| POST | `/auth/login` | Вход по логину **или** email + пароль |
| POST | `/auth/refresh` | Новый access token по cookie refresh |
| POST | `/auth/logout` | Отзыв refresh-сессии |
| GET | `/auth/me` | Текущий пользователь (Bearer) |
| GET | `/favorites` | Список избранных вакансий |
| POST | `/favorites/status` | Какие вакансии из переданного списка в избранном |
| POST | `/favorites/toggle` | Добавить / убрать одну вакансию (ключ source + external_id) |

Префикс роутера: **`/resume`** (без изменений; подбор **не** учитывает избранное).

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/resume/upload` | Загрузка файла; возврат превью текста |
| POST | `/resume/analyze` | Полный разбор резюме + `embedding_backend` |
| POST | `/resume/match` | Разбор, вакансии, ранжирование, рекомендации, метаданные источников |

Сервисные маршруты: **`GET /health`**, **`GET /docs`** (Swagger), **`GET /`**.

## ML-компоненты (сервер)

| Компонент | Назначение | Модуль |
|-----------|------------|--------|
| Дообучение SBERT | Пары резюме–вакансия, contrastive | `server/app/ml/training/train_sbert.py` |
| Классификатор роли | Top-k роли, поисковый запрос | `server/app/ml/role_classifier.py` |
| Skill Matcher | Сопоставление навыков (косинус эмбеддингов) | `server/app/ml/skill_matcher.py` |
| Анализ резюме | Текст → структура (навыки, город, уровень, …) | `server/app/ml/resume_analyzer.py` |
| Навыки вакансии | Извлечение из описания | `server/app/ml/vacancy_skills.py` |

## Быстрый старт

### Docker

Нужны [Docker](https://docs.docker.com/get-docker/) и Docker Compose v2.

```bash
# из корня репозитория WorkHunter
docker compose up --build
```

- Веб‑клиент: **http://localhost** (порт 80). Nginx проксирует на backend: **`/resume`**, **`/auth`**, **`/favorites`**, **`/health`**, **`/docs`**, **`/openapi.json`**, **`/redoc`** (лимит тела запроса для загрузки резюме — **20 MB**).
- С базой данных: в Compose поднимается **PostgreSQL** (`postgres`), backend получает **`DATABASE_URL`**. Задайте **`JWT_SECRET`** в окружении для продакшена (в файле compose есть значение по умолчанию для разработки).
- API напрямую: **http://localhost:8000** (удобно для Swagger: http://localhost:8000/docs).

При необходимости передайте учётные данные HH через переменные окружения хоста (см. `docker-compose.yml`: `HH_CLIENT_ID`, `HH_CLIENT_SECRET`, `HH_USER_AGENT`).

Первый запрос к подбору может занять время: подгружаются веса SBERT / Hugging Face.

Образ backend собирается с **`server/requirements-docker.txt`** (без компонентов, специфичных только для Windows).

### Без Docker

- Python **3.10+**
- Node.js **18+**

**Backend**

```bash
cd server
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
pip install sentence-transformers torch accelerate datasets pytest

# Локально нужны PostgreSQL и переменные DATABASE_URL / JWT_SECRET (см. server/env.example).

# Опционально: генерация данных и дообучение SBERT
python -m app.ml.training.generate_dataset
python -m app.ml.training.train_sbert

uvicorn app.main:app --reload --port 8000
```

Файл **`server/.env`** (опционально): `DATABASE_URL`, `JWT_SECRET`, `HH_CLIENT_ID`, `HH_CLIENT_SECRET`, `HH_USER_AGENT`, `CORS_ORIGINS` (список origin через запятую; иначе — дефолтные localhost / 127.0.0.1 и порты 5173, 80).

**Frontend**

```bash
cd client
npm install
npm run dev
```

Приложение: **http://localhost:5173**. Рекомендуется не задавать **`VITE_API_BASE_URL`**, чтобы запросы шли на тот же origin и через **proxy в `vite.config.ts`** попадали на backend (**cookies** для `/auth`). Если указать прямой URL API (`http://127.0.0.1:8000`), сессия в httpOnly cookie между разными origin может не работать без дополнительной настройки.

### Тесты

```bash
cd server
python -m pytest tests/ -v
```

## Структура проекта (фрагмент)

```
WorkHunter/
├── README.md
├── docker-compose.yml
├── notebooks/
├── data/
├── server/
│   ├── requirements.txt
│   ├── requirements-docker.txt
│   ├── models/
│   │   ├── sbert_finetuned/          # дообученная SBERT (при наличии)
│   │   └── ranker_weights.json       # опциональные веса ранжировщика (4 признака)
│   └── app/
│       ├── main.py
│       ├── api/resume.py
│       ├── ml/                       # анализ резюме, роли, навыки, обучение SBERT
│       └── services/
│           ├── embedding_service.py
│           ├── matching_service.py
│           ├── vacancy_service.py    # HH, Trudvsem, Habr, Rabota.ru
│           ├── rabota_serp.py        # парсинг Rabota.ru
│           ├── hh_token.py           # OAuth2 для HH (опционально)
│           ├── location_hints.py     # эвристики (в т.ч. удалёнка)
│           ├── recommendation_service.py
│           └── file_parser.py
├── client/
│   └── src/
│       ├── App.tsx
│       ├── TemplatePage.tsx
│       └── config.ts
```

## Эксперименты

Ноутбуки в `notebooks/`: анализ датасета, дообучение SBERT, эксперименты по ранжированию.

## Технологический стек

**Backend:** Python, FastAPI, sentence-transformers, scikit-learn, PyTorch (через зависимости transformers), requests.

**Frontend:** React, TypeScript, Vite.

**ML:** SBERT (fine-tuned при наличии модели / иначе generic), TF-IDF fallback, косинусное сходство.

**Интеграции:** HeadHunter API, opendata.trudvsem.ru, Habr Career API, парсинг HTML Rabota.ru.
