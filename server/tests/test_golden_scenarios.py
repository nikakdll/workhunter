"""Тесты золотого набора и совместимости с evaluation.metrics."""

import pytest

from evaluation.golden import (
    load_golden_data,
    load_golden_scenarios,
    validate_scenario,
    golden_file_path,
)
from evaluation.metrics import evaluate


def test_golden_file_exists():
    assert golden_file_path().is_file()


def test_load_golden_has_meta_and_scenarios():
    data = load_golden_data()
    assert "meta" in data
    assert data["meta"].get("format_version") == 1
    scenarios = load_golden_scenarios()
    assert len(scenarios) >= 2


def test_each_scenario_validates():
    for sc in load_golden_scenarios():
        validate_scenario(sc)


def test_metrics_perfect_ranking():
    rel = ["a", "b", "c"]
    ranked = ["a", "b", "c", "x", "y"]
    m = evaluate(ranked, rel, k_values=(3, 5))
    assert m["nDCG@3"] == 1.0
    assert m["P@3"] == 1.0


def test_golden_g01_id_present():
    ids = {s["id"] for s in load_golden_scenarios()}
    assert "g01" in ids and "g02" in ids
