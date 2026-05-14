"""Проверка приоритета строки profession_query."""

from app.api.resume import resolve_profession_query


def test_desired_wins():
    q, src = resolve_profession_query(
        "Senior Python",
        [{"search_query": "Product Manager", "label": "X"}],
        ["Junior Dev"],
    )
    assert q == "Senior Python"
    assert src == "desired_position"


def test_ml_second():
    q, src = resolve_profession_query(
        None,
        [{"search_query": "Backend Python", "label": "Y"}],
        ["QA Engineer"],
    )
    assert "Backend" in q or "Python" in q
    assert src == "ml_role"


def test_position_third():
    q, src = resolve_profession_query(
        None,
        [],
        ["Mobile Developer"],
    )
    assert q == "Mobile Developer"
    assert src == "resume_position"


def test_default():
    q, src = resolve_profession_query(None, [], [])
    assert q == "разработчик"
    assert src == "default"
