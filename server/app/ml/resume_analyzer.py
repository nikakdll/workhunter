import re
from app.ml.preprocessing import normalize_text
from app.ml.skill_dictionary import SKILL_ALIASES
from app.ml.position_dictionary import POSITION_ALIASES
from app.ml.education_dictionary import EDUCATION_KEYWORDS
from app.ml.ner_extractor import extract_ner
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
    r"(?:опыт работы|experience|образование|education|проекты|projects|"
    r"достижения|achievements|о себе|about|контакты|contacts|"
    r"рекомендации|references)",
    re.IGNORECASE,
)


def _extract_skill_sections(text: str) -> list[str]:
    """
    Находит секции навыков в тексте резюме и возвращает их содержимое.
    Если секций не найдено, возвращает весь текст.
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
            current.append(stripped)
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

    return sections if sections else [text]


class ResumeAnalyzer:
    @staticmethod
    def extract_skills(text: str) -> list[str]:
        """
        Двухфазное извлечение навыков:
        1. Поиск в секциях резюме (заголовки «Навыки», «Стек» и т.д.)
           — более точный контекст, навыки из секций получают приоритет.
        2. Поиск по всему тексту — подстраховка, если секций нет.

        Навык считается найденным, если встречается хотя бы в одном источнике.
        """
        found_skills: set[str] = set()

        # Фаза 1: поиск в секциях навыков
        sections = _extract_skill_sections(text)
        for section in sections:
            normalized = normalize_text(section)
            for canonical_skill, aliases in SKILL_ALIASES.items():
                if canonical_skill in found_skills:
                    continue
                for alias in aliases:
                    pattern = r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)"
                    if re.search(pattern, normalized):
                        found_skills.add(canonical_skill)
                        break

        # Фаза 2: поиск по всему тексту (ловим навыки, упомянутые в описании опыта)
        full_normalized = normalize_text(text)
        for canonical_skill, aliases in SKILL_ALIASES.items():
            if canonical_skill in found_skills:
                continue
            for alias in aliases:
                pattern = r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)"
                if re.search(pattern, full_normalized):
                    found_skills.add(canonical_skill)
                    break

        return sorted(found_skills)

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
    def extract_positions(text: str) -> list[str]:
        normalized = normalize_text(text)
        found_positions = []

        for canonical_position, aliases in POSITION_ALIASES.items():
            for alias in aliases:
                # Normalize hyphen variants: "frontend-разработчик" → "frontend разработчик"
                alias_norm = alias.lower().replace("-", " ")
                text_norm = normalized.replace("-", " ")
                pattern = r"(?<!\w)" + re.escape(alias_norm) + r"(?!\w)"
                if re.search(pattern, text_norm):
                    found_positions.append(canonical_position)
                    break

        return sorted(found_positions)

    @staticmethod
    def extract_experience_years(text: str) -> int | None:
        normalized = normalize_text(text)

        patterns = [
            r"опыт работы[:\s]+(\d+)",
            r"experience[:\s]+(\d+)",
            r"(\d+)\s+years",
            r"(\d+)\s+year",
            r"(\d+)\s+лет",
            r"(\d+)\s+года",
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
    def extract_education(text: str) -> list[str]:
        normalized = normalize_text(text)
        found_education = []

        for education_type, aliases in EDUCATION_KEYWORDS.items():
            for alias in aliases:
                pattern = r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)"
                if re.search(pattern, normalized):
                    found_education.append(education_type)
                    break

        return sorted(found_education)

    @staticmethod
    def extract_city(text: str) -> str | None:
        """
        Определяет город проживания кандидата.

        Порядок приоритетов:
        1. Явные секции: «Город:», «Местоположение:», «Location:», «Проживаю в:» и т.д.
        2. Обход всех LOC-сущностей Natasha — ищем первую, совпадающую со словарём городов.
        3. Сканирование всего текста по словарю алиасов.

        Возвращает каноническое название или None.
        """
        # 1. Явные метки в тексте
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
                # Вернём как есть, если в словаре не нашли (полезно для редких городов)
                if len(candidate) >= 3:
                    return candidate.capitalize()

        # 2. NER LOC-сущности
        try:
            ner_result = extract_ner(text)
            for loc in ner_result.locations:
                canonical = normalize_city(loc)
                if canonical:
                    return canonical
                # Если LOC-сущность из текста выглядит как известный город
                if loc.strip() in CITY_TO_HH_AREA:
                    return loc.strip()
        except Exception:
            pass

        # 3. Прямое сканирование по алиасам (грубый поиск)
        text_lower = text.lower()
        for alias, canonical in CITY_ALIASES.items():
            pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
            if re.search(pattern, text_lower):
                return canonical

        return None

    @staticmethod
    def extract_companies(text: str) -> list[str]:
        """
        Извлекает компании двумя методами:
        1. Regex (явные паттерны типа «компания: ...»)
        2. NER Natasha — определяет ORG-сущности
        Результаты объединяются и дедуплицируются.
        """
        companies: list[str] = []

        # --- rule-based ---
        patterns = [
            r'компания[:\s]+"?([^"\n,]+)"?',
            r'company[:\s]+"?([^"\n,]+)"?',
            r'ооо\s+"([^"]+)"',
            r'зао\s+"([^"]+)"',
            r'ao\s+"?([^"\n,]+)"?',
        ]
        for pattern in patterns:
            for match in re.findall(pattern, text, flags=re.IGNORECASE):
                value = match.strip()
                if value and value not in companies:
                    companies.append(value)

        # --- NER ---
        ner_result = extract_ner(text)
        for org in ner_result.organizations:
            if org not in companies:
                companies.append(org)

        return companies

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
        positions = ResumeAnalyzer.extract_positions(text)
        desired_position_raw = ResumeAnalyzer.extract_desired_position_raw(text)
        experience_years = ResumeAnalyzer.extract_experience_years(text)
        level = ResumeAnalyzer.detect_level(experience_years)
        education = ResumeAnalyzer.extract_education(text)
        companies = ResumeAnalyzer.extract_companies(text)
        city = ResumeAnalyzer.extract_city(text)

        # NER — дополнительный слой извлечения (Natasha)
        ner_result = extract_ner(text)

        analysis = {
            "skills": skills,
            "positions": positions,
            "desired_position_raw": desired_position_raw,
            "experience_years": experience_years,
            "level": level,
            "city": city,
            "education": education,
            "companies": companies,
            "ner_organizations": ner_result.organizations,
            "ner_persons": ner_result.persons,
            "text_length": len(text),
        }

        analysis["summary"] = ResumeAnalyzer.build_summary(analysis)
        return analysis