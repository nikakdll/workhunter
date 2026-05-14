import re
from app.ml.preprocessing import normalize_text
from app.ml.skill_matcher import extract_raw_skills, normalize_skill_tokens
from app.ml.city_dictionary import CITY_ALIASES, CITY_TO_HH_AREA, normalize_city

# Заголовки секций резюме, после которых перечисляются навыки
_SKILL_SECTION_HEADERS = re.compile(
    r"(?:навыки|skills|технологии|technologies|стек|tech stack|"
    r"инструменты|tools|компетенции|competencies|знания|expertise|"
    r"используемые технологии|ключевые навыки|hard skills|soft skills)"
    r"\s*[:\-–—]?",
    re.IGNORECASE,
)

# Заголовки, которые сигнализируют о конце секции навыков
_SECTION_END = re.compile(
    r"(?:^опыт\s*:|^опыт\s+работы|"
    r"^experience(\s+work)?\s*:|^work\s*experience|"
    r"^образование|^education|"
    r"^проекты|^projects|"
    r"^достижения|^achievements|"
    r"^о\s+себе|^about|"
    r"^контакты|^contacts|"
    r"^рекомендации|^references|"
    r"^желаем[а-я]*\s+должност|^desired\s+position|"
    r"^фио|^(?:it\s*)?роль\s*:)",
    re.IGNORECASE,
)

_SKILL_LABEL_PREFIX = re.compile(
    r"^(?:навыки|skills|технологии|technologies|стек|tech stack|stack)\s*:\s*(.+)$",
    re.IGNORECASE,
)


def _clean_skill_token(t: str) -> str:
    """Убирает префикс «Навыки:» из токена, если он попал в сплит целиком."""
    t = t.strip()
    m = _SKILL_LABEL_PREFIX.match(t)
    if m:
        inner = m.group(1).strip()
        return inner.split(",")[0].strip() if inner else t
    return t


def _extract_skill_sections(text: str) -> list[str]:
    """
    Содержимое явных секций, начинающихся с заголовка вроде «Навыки» / «Skills».
    Если такого заголовка нет — пусто (не подменяем весь документ).
    """
    sections: list[str] = []
    lines = text.splitlines()
    in_section = False
    current: list[str] = []

    for line in lines:
        stripped = line.strip()
        if _SKILL_SECTION_HEADERS.search(stripped):
            if current:
                sections.append("\n".join(current))
                current = []
            in_section = True
            # «Навыки: Python, …» на одной строке — не терять перечисление после заголовка
            remainder = _SKILL_SECTION_HEADERS.sub("", stripped, count=1).strip()
            if remainder:
                current.append(remainder)
            continue

        if in_section:
            if _SECTION_END.search(stripped) and not _SKILL_SECTION_HEADERS.search(stripped):
                sections.append("\n".join(current))
                current = []
                in_section = False
            else:
                current.append(stripped)

    if current:
        sections.append("\n".join(current))

    return sections


def _collect_skill_tokens(text: str) -> list[str]:
    """
    Собирает сырые токены только из явных секций «Навыки» / «Skills» и т.п.
    (без разбора опыта, должности и остального текста резюме).
    """
    tokens: list[str] = []
    for section in _extract_skill_sections(text):
        for raw in extract_raw_skills(section):
            cleaned = _clean_skill_token(raw)
            if cleaned:
                tokens.append(cleaned)
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        k = t.lower().strip()
        if k and k not in seen:
            seen.add(k)
            out.append(t)
    return out


class ResumeAnalyzer:
    @staticmethod
    def extract_skills(text: str) -> list[str]:
        """
        Навыки для UI и мэтчинга: только перечисление в секциях, начинающихся
        с заголовка «Навыки» / «Skills» / «Стек» и т.д., без остального текста резюме.
        """
        return normalize_skill_tokens(_collect_skill_tokens(text))

    @staticmethod
    def extract_desired_position_raw(text: str) -> str | None:
        """
        Извлекает желаемую должность напрямую из секции резюме
        без сверки со словарём. Это позволяет поддерживать любую
        IT-специальность, не ограничиваясь заранее заданным списком.

        Ищет паттерны вида:
          ЖЕЛАЕМАЯ ДОЛЖНОСТЬ
          Frontend-разработчик
        или
          Желаемая должность: Frontend-разработчик
        """
        patterns = [
            # После метки с двоеточием на той же строке
            r"(?:желаемая\s+должность|desired\s+position|position\s+desired|цель|objective)"
            r"\s*[:–—]\s*([^\n]{2,80})",
            # Следующая непустая строка после заголовка секции
            r"(?:желаемая\s+должность|desired\s+position)\s*\n+\s*([^\n]{2,80})",
        ]
        for pattern in patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                raw = m.group(1).strip().strip(".,;")
                if raw:
                    return raw
        return None

    @staticmethod
    def extract_positions(text: str, skills: list[str] | None = None) -> list[str]:
        """
        Определяет IT-роли кандидата через ML (RoleClassifier + эмбеддинги),
        без словаря алиасов. skills — уже извлечённые навыки (если известны).
        """
        from app.ml.role_classifier import RoleClassifier

        desired = ResumeAnalyzer.extract_desired_position_raw(text)
        sk = skills if skills is not None else ResumeAnalyzer.extract_skills(text)
        roles = RoleClassifier.classify(
            desired_position_raw=desired,
            skills=sk,
            positions=[],
            top_k=3,
            resume_text=text,
        )
        if not roles:
            return []
        min_score = 0.12
        labels = [r["label"] for r in roles if r["score"] >= min_score]
        if not labels:
            labels = [roles[0]["label"]]
        return labels

    @staticmethod
    def extract_experience_years(text: str) -> int | None:
        raw = text
        normalized = normalize_text(text)
        low = raw.lower()

        if re.search(
            r"без\s+опыта|нет\s+опыта|no\s+experience|без\s+коммерческого",
            low,
        ):
            return 0

        # Диапазоны: «0-1 год», «от 0 до 1 года», «1-2 года» — берём верхнюю границу для уровня
        range_m = re.search(
            r"(?:опыт\s+работы\s*)?[:\s]*(\d+)\s*[-–—]\s*(\d+)\s*(?:год|лет|года|years?)",
            normalized,
            re.IGNORECASE,
        )
        if range_m:
            hi = max(int(range_m.group(1)), int(range_m.group(2)))
            return hi

        patterns = [
            r"опыт работы[:\s]+(\d+)",
            r"experience[:\s]+(\d+)",
            r"(\d+)\s+years",
            r"(\d+)\s+year",
            r"(\d+)\s+лет",
            r"(\d+)\s+года",
            r"стаж[:\s]+(\d+)\s*(?:год|лет|года)?",
        ]

        for pattern in patterns:
            match = re.search(pattern, normalized)
            if match:
                return int(match.group(1))

        return None

    @staticmethod
    def detect_level(experience_years: int | None) -> str:
        if experience_years is None:
            return "Нет данных"
        if experience_years == 0:
            return "Intern"
        if experience_years < 2:
            return "Junior"
        if experience_years < 5:
            return "Middle"
        return "Senior"

    @staticmethod
    def infer_level_from_resume_labels(text: str) -> str | None:
        """Явные маркеры уровня в тексте резюме, если по годам не удалось."""
        t = text.lower()
        if re.search(r"\bintern\b|стаж[её]р|internship|стажировк", t):
            return "Intern"
        if re.search(r"\bjunior\b|джуниор|джун\b", t):
            return "Junior"
        if re.search(r"\bmiddle\b|мидл|мид\b", t):
            return "Middle"
        if re.search(r"\bsenior\b|сеньор|синьор", t):
            return "Senior"
        return None

    @staticmethod
    def extract_city(text: str) -> str | None:
        """
        Определяет город проживания кандидата.

        Порядок приоритетов:
        1. Явные секции: «Город:», «Местоположение:», «Location:» и т.д.
        2. Сканирование всего текста по словарю алиасов.

        Возвращает каноническое название или None.
        """
        label_patterns = [
            r"(?:город|city|location|местоположение|проживание|проживаю в|живу в|нахожусь в)"
            r"\s*[:\-–—]\s*([^\n,;]+)",
        ]
        for pattern in label_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                candidate = m.group(1).strip()
                canonical = normalize_city(candidate)
                if canonical:
                    return canonical
                if len(candidate) >= 3:
                    return candidate.capitalize()

        text_lower = text.lower()
        for alias, canonical in CITY_ALIASES.items():
            pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
            if re.search(pattern, text_lower):
                return canonical

        return None

    @staticmethod
    def build_summary(analysis: dict) -> str:
        positions = ", ".join(analysis.get("positions", [])) or "не определены"
        level = analysis.get("level", "Unknown")
        skills = ", ".join(analysis.get("skills", [])[:5]) or "не определены"

        return (
            f"Кандидат ориентирован на позиции: {positions}. "
            f"Предполагаемый уровень: {level}. "
            f"Ключевые навыки: {skills}."
        )

    @staticmethod
    def analyze(text: str) -> dict:
        skills = ResumeAnalyzer.extract_skills(text)
        desired_position_raw = ResumeAnalyzer.extract_desired_position_raw(text)
        positions = ResumeAnalyzer.extract_positions(text, skills=skills)
        experience_years = ResumeAnalyzer.extract_experience_years(text)
        level = ResumeAnalyzer.detect_level(experience_years)
        if level == "Нет данных":
            inferred = ResumeAnalyzer.infer_level_from_resume_labels(text)
            if inferred:
                level = inferred
        city = ResumeAnalyzer.extract_city(text)

        analysis = {
            "skills": skills,
            "positions": positions,
            "desired_position_raw": desired_position_raw,
            "experience_years": experience_years,
            "level": level,
            "city": city,
            "text_length": len(text),
        }

        analysis["summary"] = ResumeAnalyzer.build_summary(analysis)
        return analysis