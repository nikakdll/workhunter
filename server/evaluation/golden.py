"""
Загрузка золотого набора из golden_scenarios.json (рядом с этим модулем).

Полноразмерные синтетические кейсы и пул v01..v20 по-прежнему в
evaluation.test_cases; JSON дополняет хранение и документирование формата.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_GOLDEN_PATH = Path(__file__).resolve().parent / "golden_scenarios.json"


def golden_file_path() -> Path:
    return _GOLDEN_PATH


def load_golden_data(path: Path | None = None) -> dict[str, Any]:
    """Читает и парсит JSON. Raises json.JSONDecodeError, FileNotFoundError."""
    p = path or _GOLDEN_PATH
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_golden_scenarios(path: Path | None = None) -> list[dict[str, Any]]:
    """Список сценариев (поле scenarios)."""
    data = load_golden_data(path)
    raw = data.get("scenarios")
    if not isinstance(raw, list):
        raise ValueError("golden_scenarios: поле 'scenarios' должно быть списком")
    return [s for s in raw if isinstance(s, dict)]


def validate_scenario(sc: dict[str, Any]) -> None:
    """Проверяет обязательные ключи; ValueError при ошибке."""
    for key in ("id", "name", "relevant_vacancy_ids"):
        if key not in sc:
            raise ValueError(f"сценарий без обязательного ключа: {key}")
    if not isinstance(sc.get("relevant_vacancy_ids"), list) or not sc["relevant_vacancy_ids"]:
        raise ValueError(f"сценарий {sc.get('id')}: relevant_vacancy_ids — непустой список str")
    for rid in sc["relevant_vacancy_ids"]:
        if not isinstance(rid, str):
            raise ValueError(f"сценарий {sc.get('id')}: id вакансии должен быть строкой")
    if "resume_text" in sc and not isinstance(sc.get("resume_text"), str):
        raise ValueError(f"сценарий {sc.get('id')}: resume_text должен быть строкой")
