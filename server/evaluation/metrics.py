"""
Метрики качества ранжирования вакансий.

precision_at_k  — доля релевантных в топ-K выдачи
recall_at_k     — доля найденных релевантных от всех релевантных
ndcg_at_k       — нормализованный дисконтированный кумулятивный прирост
average_precision — площадь под precision-recall кривой (для MAP)
"""

from __future__ import annotations

import math


def precision_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Доля релевантных среди первых k результатов."""
    if not ranked_ids or k <= 0:
        return 0.0
    top_k = ranked_ids[:k]
    hits = sum(1 for rid in top_k if rid in relevant_ids)
    return hits / k


def recall_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Доля найденных релевантных среди всех релевантных."""
    if not relevant_ids or k <= 0:
        return 0.0
    top_k = ranked_ids[:k]
    hits = sum(1 for rid in top_k if rid in relevant_ids)
    return hits / len(relevant_ids)


def dcg_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Дисконтированный кумулятивный прирост."""
    dcg = 0.0
    for rank, rid in enumerate(ranked_ids[:k], start=1):
        if rid in relevant_ids:
            dcg += 1.0 / math.log2(rank + 1)
    return dcg


def ndcg_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Нормализованный DCG: делим на идеальный DCG."""
    ideal_count = min(len(relevant_ids), k)
    ideal_dcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    if ideal_dcg == 0:
        return 0.0
    return dcg_at_k(ranked_ids, relevant_ids, k) / ideal_dcg


def average_precision(ranked_ids: list[str], relevant_ids: set[str]) -> float:
    """Average Precision для одного запроса (используется для MAP)."""
    if not relevant_ids:
        return 0.0
    hits = 0
    total = 0.0
    for rank, rid in enumerate(ranked_ids, start=1):
        if rid in relevant_ids:
            hits += 1
            total += hits / rank
    return total / len(relevant_ids)


def evaluate(
    ranked_ids: list[str],
    relevant_ids: list[str],
    k_values: tuple[int, ...] = (5, 10),
) -> dict[str, float]:
    """
    Вычисляет все метрики для одного тест-кейса.

    Args:
        ranked_ids   : упорядоченный список id вакансий из ранжировщика
        relevant_ids : список релевантных id (ground truth)
        k_values     : значения K для расчёта P@K, R@K, nDCG@K

    Returns:
        dict с ключами вида "P@5", "R@5", "nDCG@5", "AP"
    """
    rel_set = set(relevant_ids)
    result: dict[str, float] = {}

    for k in k_values:
        result[f"P@{k}"]    = round(precision_at_k(ranked_ids, rel_set, k), 4)
        result[f"R@{k}"]    = round(recall_at_k(ranked_ids, rel_set, k), 4)
        result[f"nDCG@{k}"] = round(ndcg_at_k(ranked_ids, rel_set, k), 4)

    result["AP"] = round(average_precision(ranked_ids, rel_set), 4)
    return result
