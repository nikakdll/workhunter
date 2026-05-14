"""
RoleClassifier — определяет IT-специализацию кандидата методами ML.

Алгоритм:
  1. Формируем «профиль» кандидата: желаемая должность + навыки + позиции + фрагмент резюме.
  2. Кодируем профиль и каждую роль из каталога BERT-моделью (paraphrase-multilingual-MiniLM).
  3. Возвращаем топ-K ролей по косинусному сходству.

Роли из каталога описаны на двух языках, что улучшает качество сопоставления
для смешанных русско-английских резюме.
"""

from __future__ import annotations

from functools import lru_cache

# Каталог IT-ролей: (название для поиска, русское название, описание-якорь)
IT_ROLE_CATALOG: list[dict] = [
    {
        "search_query": "Frontend разработчик React TypeScript",
        "label": "Frontend Developer",
        "label_ru": "Frontend-разработчик",
        "anchor": (
            "Frontend developer React Vue Angular JavaScript TypeScript CSS HTML "
            "фронтенд разработчик веб-интерфейс Next.js Nuxt.js"
        ),
    },
    {
        "search_query": "Backend разработчик Python API",
        "label": "Backend Developer",
        "label_ru": "Backend-разработчик",
        "anchor": (
            "Backend developer Python Django FastAPI REST API PostgreSQL бэкенд "
            "разработчик серверная разработка микросервисы"
        ),
    },
    {
        "search_query": "Fullstack разработчик React Python",
        "label": "Fullstack Developer",
        "label_ru": "Fullstack-разработчик",
        "anchor": (
            "Fullstack developer React Node.js Python JavaScript backend frontend "
            "full-stack разработчик"
        ),
    },
    {
        "search_query": "iOS Android мобильный разработчик",
        "label": "Mobile Developer",
        "label_ru": "Мобильный разработчик",
        "anchor": (
            "Mobile developer iOS Android Swift Kotlin React Native Flutter "
            "мобильный разработчик приложения"
        ),
    },
    {
        "search_query": "DevOps инженер Kubernetes CI/CD",
        "label": "DevOps Engineer",
        "label_ru": "DevOps-инженер",
        "anchor": (
            "DevOps engineer Docker Kubernetes CI/CD Terraform Ansible Linux "
            "инфраструктура облако deployment pipeline"
        ),
    },
    {
        "search_query": "Data Scientist машинное обучение",
        "label": "Data Scientist",
        "label_ru": "Data Scientist",
        "anchor": (
            "Data Scientist machine learning deep learning Python PyTorch TensorFlow "
            "NLP computer vision модели данные аналитика"
        ),
    },
    {
        "search_query": "Data Engineer ETL pipeline данные",
        "label": "Data Engineer",
        "label_ru": "Data Engineer",
        "anchor": (
            "Data Engineer ETL pipeline Airflow Spark Kafka ClickHouse инженер данных "
            "хранилища хранение обработка"
        ),
    },
    {
        "search_query": "QA инженер тестирование автоматизация",
        "label": "QA Engineer",
        "label_ru": "QA-инженер",
        "anchor": (
            "QA Engineer тестировщик test automation Selenium pytest автотесты "
            "quality assurance manual testing регрессия"
        ),
    },
    {
        "search_query": "System Administrator сетевой инженер",
        "label": "System Administrator",
        "label_ru": "Системный администратор",
        "anchor": (
            "System administrator Linux Windows сетевой инженер администрирование "
            "серверы DNS firewall мониторинг"
        ),
    },
    {
        "search_query": "Системный аналитик бизнес аналитик",
        "label": "System Analyst",
        "label_ru": "Системный аналитик",
        "anchor": (
            "System analyst бизнес-аналитик требования UML BPMN интеграции "
            "системный анализ ТЗ документация"
        ),
    },
    {
        "search_query": "Информационная безопасность пентест",
        "label": "Security Engineer",
        "label_ru": "Инженер по безопасности",
        "anchor": (
            "Security engineer информационная безопасность penetration testing "
            "пентест vulnerability SIEM кибербезопасность"
        ),
    },
    {
        "search_query": "MLOps инженер модели продакшн",
        "label": "MLOps Engineer",
        "label_ru": "MLOps-инженер",
        "anchor": (
            "MLOps engineer machine learning operations деплой моделей "
            "ML platform Kubeflow MLflow model serving"
        ),
    },
    {
        "search_query": "UI UX дизайнер интерфейс",
        "label": "UI/UX Designer",
        "label_ru": "UI/UX-дизайнер",
        "anchor": (
            "UI UX designer Figma интерфейс пользователь дизайн prototype "
            "wireframe веб-дизайн продуктовый дизайн"
        ),
    },
    {
        "search_query": "Product Manager продуктовый менеджер",
        "label": "Product Manager",
        "label_ru": "Продуктовый менеджер",
        "anchor": (
            "Product manager продуктовый менеджер roadmap backlog JTBD метрики "
            "A/B тест стратегия продукт"
        ),
    },
]


@lru_cache(maxsize=1)
def _get_anchor_embeddings():
    """Кодирует якорные описания всех ролей один раз и кэширует."""
    from app.services.embedding_service import EmbeddingService  # noqa: PLC0415

    anchors = [role["anchor"] for role in IT_ROLE_CATALOG]
    return EmbeddingService.encode(anchors)


class RoleClassifier:
    """
    ML-классификатор IT-роли на основе косинусного сходства BERT-эмбеддингов.
    """

    @staticmethod
    def classify(
        desired_position_raw: str | None,
        skills: list[str],
        positions: list[str],
        top_k: int = 3,
        resume_text: str | None = None,
    ) -> list[dict]:
        """
        Возвращает список топ-k ролей с полями:
          - label: английское название роли
          - label_ru: русское название
          - search_query: строка для поиска вакансий на HH
          - score: уверенность 0..1

        resume_text — фрагмент резюме (без словарей), если навыки/должность
        не извлечены; усиливает классификацию по контексту.
        """
        import numpy as np  # noqa: PLC0415
        from app.services.embedding_service import EmbeddingService  # noqa: PLC0415

        # Формируем профиль кандидата
        parts: list[str] = []
        if desired_position_raw:
            # Повторяем дважды — это усиливает вес желаемой должности
            parts.append(desired_position_raw)
            parts.append(desired_position_raw)
        if positions:
            parts.extend(positions[:3])
        if skills:
            parts.append(" ".join(skills[:15]))
        profile_text = " ".join(parts).strip()

        if not profile_text and resume_text:
            profile_text = resume_text[:4000].strip()

        if not profile_text:
            return []

        try:
            profile_vec = EmbeddingService.encode([profile_text])[0]  # (384,)
            anchor_vecs = _get_anchor_embeddings()                      # (N, 384)
            scores = (anchor_vecs @ profile_vec).tolist()

            indexed = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
            result = []
            for idx, score in indexed[:top_k]:
                role = IT_ROLE_CATALOG[idx]
                result.append(
                    {
                        "label": role["label"],
                        "label_ru": role["label_ru"],
                        "search_query": role["search_query"],
                        "score": round(float(score), 4),
                    }
                )
            return result
        except Exception:
            return []

    @staticmethod
    def best_search_query(
        desired_position_raw: str | None,
        skills: list[str],
        positions: list[str],
        resume_text: str | None = None,
    ) -> str:
        """
        Возвращает оптимальную строку для поиска вакансий.

        Приоритеты:
        1. Сырой текст желаемой должности (если явно указана в резюме)
        2. ML-определённая роль через BERT (в т.ч. по фрагменту resume_text)
        3. Первая позиция из ML-списка positions
        4. Ключевые навыки
        """
        # 1. Явная желаемая должность из резюме — наиболее точный сигнал
        if desired_position_raw:
            return desired_position_raw.strip()

        # 2. ML-классификация
        roles = RoleClassifier.classify(
            desired_position_raw=None,
            skills=skills,
            positions=positions,
            top_k=1,
            resume_text=resume_text,
        )
        if roles:
            return roles[0]["search_query"]

        # 3. Позиции из анализа (ML)
        if positions:
            return positions[0]

        # 4. Навыки как крайний фоллбэк (без "python developer")
        if skills:
            return " ".join(skills[:5])

        return "разработчик"
