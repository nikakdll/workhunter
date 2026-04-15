"""
NER-модуль на базе Natasha для извлечения организаций, персон и локаций из резюме.
Использует NewsNERTagger без MorphVocab — совместимо с Python 3.13.
Модели загружаются один раз при первом вызове (lazy singleton).
"""

from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple


class NerResult(NamedTuple):
    organizations: list[str]
    persons: list[str]
    locations: list[str]


@lru_cache(maxsize=1)
def _load_natasha():
    """Загружает компоненты Natasha один раз и кэширует в памяти."""
    from natasha import Doc, NewsEmbedding, NewsNERTagger, Segmenter

    segmenter = Segmenter()
    emb = NewsEmbedding()
    ner_tagger = NewsNERTagger(emb)
    return segmenter, ner_tagger, Doc


def extract_ner(text: str) -> NerResult:
    """
    Извлекает именованные сущности (ORG, PER, LOC) из текста резюме.

    Не использует MorphVocab/pymorphy2, поэтому совместимо с Python 3.13.
    Извлечённые сущности берутся в исходном написании (span.text).

    Returns:
        NerResult(organizations, persons, locations)
    """
    if not text or not text.strip():
        return NerResult(organizations=[], persons=[], locations=[])

    try:
        segmenter, ner_tagger, Doc = _load_natasha()

        doc = Doc(text[:6000])
        doc.segment(segmenter)
        doc.tag_ner(ner_tagger)

        organizations: list[str] = []
        persons: list[str] = []
        locations: list[str] = []

        for span in doc.spans:
            value = span.text.strip()
            if not value or len(value) < 2:
                continue
            if span.type == "ORG":
                if value not in organizations:
                    organizations.append(value)
            elif span.type == "PER":
                if value not in persons:
                    persons.append(value)
            elif span.type == "LOC":
                if value not in locations:
                    locations.append(value)

        return NerResult(organizations=organizations, persons=persons, locations=locations)

    except Exception:
        return NerResult(organizations=[], persons=[], locations=[])
