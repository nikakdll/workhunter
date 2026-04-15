"""
Скрипт оффлайн-оценки качества ранжирования.

Запуск:
    cd server
    .\.venv\Scripts\python.exe evaluation/run_evaluation.py

Выводит:
  - Подробную таблицу по каждому тест-кейсу
  - Сводную таблицу (средние метрики по трём ранжировщикам)
  - Итоговый вывод для диплома
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.metrics import evaluate
from evaluation.rankers import HybridRanker, RuleBasedRanker, SemanticRanker
from evaluation.test_cases import TEST_CASES, VACANCY_POOL

K_VALUES = (5, 10)
RANKERS = [RuleBasedRanker(), SemanticRanker(), HybridRanker()]


def _col(text: str, width: int) -> str:
    return str(text).ljust(width)[:width]


def run() -> None:
    print("\n" + "=" * 80)
    print("  WorkHunter — Оценка качества ранжирования вакансий")
    print("=" * 80)

    # Результаты: ranker_name -> list[dict of metrics]
    all_results: dict[str, list[dict]] = {r.name: [] for r in RANKERS}

    for tc in TEST_CASES:
        rel_ids = tc["relevant_ids"]
        print(f"\n[{tc['id']}] {tc['name']}")
        print(f"  Навыки: {', '.join(tc['skills'][:5])}{'...' if len(tc['skills']) > 5 else ''}")
        print(f"  Релевантные: {', '.join(rel_ids)}")

        header = _col("Ранжировщик", 16)
        for k in K_VALUES:
            header += _col(f"P@{k}", 7) + _col(f"R@{k}", 7) + _col(f"nDCG@{k}", 9)
        header += _col("AP", 7)
        print("  " + header)
        print("  " + "-" * len(header))

        for ranker in RANKERS:
            ranked = ranker.rank(
                resume_text=tc["resume_text"],
                resume_skills=tc["skills"],
                resume_positions=tc["positions"],
                resume_level=tc["level"],
                vacancies=VACANCY_POOL,
            )
            ranked_ids = [str(v.get("id")) for v in ranked]
            m = evaluate(ranked_ids, rel_ids, k_values=K_VALUES)
            all_results[ranker.name].append(m)

            row = _col(ranker.name, 16)
            for k in K_VALUES:
                row += _col(f"{m[f'P@{k}']:.3f}", 7)
                row += _col(f"{m[f'R@{k}']:.3f}", 7)
                row += _col(f"{m[f'nDCG@{k}']:.3f}", 9)
            row += _col(f"{m['AP']:.3f}", 7)
            print("  " + row)

    # ── Сводная таблица ──
    print("\n" + "=" * 80)
    print("  ИТОГОВАЯ СВОДНАЯ ТАБЛИЦА (среднее по 15 тест-кейсам)")
    print("=" * 80)

    header = _col("Ранжировщик", 16)
    for k in K_VALUES:
        header += _col(f"P@{k}", 7) + _col(f"R@{k}", 7) + _col(f"nDCG@{k}", 9)
    header += _col("MAP", 7)
    print(header)
    print("-" * len(header))

    summary: dict[str, dict[str, float]] = {}
    for ranker in RANKERS:
        results = all_results[ranker.name]
        n = len(results)
        avg: dict[str, float] = {}
        for key in results[0]:
            avg[key] = sum(r[key] for r in results) / n
        summary[ranker.name] = avg

        row = _col(ranker.name, 16)
        for k in K_VALUES:
            row += _col(f"{avg[f'P@{k}']:.3f}", 7)
            row += _col(f"{avg[f'R@{k}']:.3f}", 7)
            row += _col(f"{avg[f'nDCG@{k}']:.3f}", 9)
        row += _col(f"{avg['AP']:.3f}", 7)
        print(row)

    print()

    # ── Вывод улучшений гибридного метода ──
    hybrid = summary["hybrid"]
    rule = summary["rule-based"]
    semantic_key = next((k for k in summary if k.startswith("semantic")), None)
    semantic = summary[semantic_key] if semantic_key else None

    print("  Прирост Hybrid vs Rule-Based:")
    for k in K_VALUES:
        delta_p = (hybrid[f"P@{k}"] - rule[f"P@{k}"]) / max(rule[f"P@{k}"], 1e-9) * 100
        delta_n = (hybrid[f"nDCG@{k}"] - rule[f"nDCG@{k}"]) / max(rule[f"nDCG@{k}"], 1e-9) * 100
        print(f"    P@{k}: {delta_p:+.1f}%   nDCG@{k}: {delta_n:+.1f}%")

    if semantic:
        print("  Прирост Hybrid vs Semantic-Only (BERT):")
        for k in K_VALUES:
            delta_p = (hybrid[f"P@{k}"] - semantic[f"P@{k}"]) / max(semantic[f"P@{k}"], 1e-9) * 100
            delta_n = (hybrid[f"nDCG@{k}"] - semantic[f"nDCG@{k}"]) / max(semantic[f"nDCG@{k}"], 1e-9) * 100
            print(f"    P@{k}: {delta_p:+.1f}%   nDCG@{k}: {delta_n:+.1f}%")

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    run()
