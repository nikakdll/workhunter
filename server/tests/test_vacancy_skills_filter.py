"""Фильтрация «шума» в навыках вакансий."""

from app.ml.vacancy_skills import filter_plausible_skill_token, filter_vacancy_skill_list


def test_rejects_cyrillic_garbage_tokens():
    assert filter_plausible_skill_token("сбор") is False
    assert filter_plausible_skill_token("за") is False
    assert filter_plausible_skill_token("со") is False
    assert filter_plausible_skill_token("ищем") is False
    assert filter_plausible_skill_token("дит") is False


def test_keeps_latin_tech():
    assert filter_plausible_skill_token("Docker") is True
    assert filter_plausible_skill_token("CI/CD") is True


def test_filter_vacancy_skill_list_strips_garbage():
    assert filter_vacancy_skill_list(["Python", "сбор", "Docker", "за"]) == ["Python", "Docker"]


def test_rabota_detail_description_extraction():
    from app.services.rabota_serp import extract_vacancy_description_html

    page = """
    <div class="vacancy-card__description"><div itemprop="description">
    <strong>Задачи:</strong><ul><li>CI/CD</li></ul>
    </div> <!----> <div class="vacancy-card-questions"></div>
    """
    frag = extract_vacancy_description_html(page)
    assert "CI/CD" in frag


def test_rabota_parse_minimal_html():
    from app.services.rabota_serp import parse_rabota_serp_html

    sample = """
    <div data-key="123:r-vacancy-preview-card"><article class="vacancy-preview-card">
    <h3 class="vacancy-preview-card__title"><a>Python dev</a></h3>
    <div class="vacancy-preview-card__short-description">Need Py</div>
    <div class="vacancy-preview-card__company-name"><a>ACME</a></div>
    <span class="vacancy-preview-location__address-text">м. Сокол</span>
    </article></div>
    """
    rows = parse_rabota_serp_html(sample)
    assert len(rows) == 1
    assert rows[0]["id"] == "123"
    assert "Python" in rows[0]["title"]
    assert rows[0]["company"] == "ACME"
    assert "Сокол" in rows[0]["address_text"]

