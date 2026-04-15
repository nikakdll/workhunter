"""
EmbeddingService — семантическое сходство текстов.

Стратегия загрузки с автоматическим fallback:
  1. Fine-tuned SBERT (server/models/sbert_finetuned/)
     — дообученная модель для задачи resume-vacancy matching.
  2. Generic SBERT (paraphrase-multilingual-MiniLM-L12-v2)
     — pretrained модель, если fine-tuned не найдена.
  3. TF-IDF + cosine similarity (scikit-learn)
     — всегда доступен, не требует загрузки модели.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

logger = logging.getLogger(__name__)

_BASE_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
_FINETUNED_PATH = Path(__file__).resolve().parents[2] / "models" / "sbert_finetuned"
_active_model_name: str = "none"


@lru_cache(maxsize=1)
def _try_load_bert():
    """Загружает SBERT: fine-tuned → generic → None."""
    global _active_model_name
    try:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        config_path = _FINETUNED_PATH / "config_sentence_transformers.json"
        if _FINETUNED_PATH.exists() and config_path.exists():
            logger.info("Loading fine-tuned SBERT from %s", _FINETUNED_PATH)
            model = SentenceTransformer(str(_FINETUNED_PATH))
            _active_model_name = "SBERT (fine-tuned)"
            logger.info("Fine-tuned SBERT loaded successfully.")
            return model

        logger.info("Fine-tuned model not found, loading generic: %s", _BASE_MODEL_NAME)
        model = SentenceTransformer(_BASE_MODEL_NAME)
        _active_model_name = "SBERT (generic)"
        logger.info("Generic SBERT loaded successfully.")
        return model
    except Exception as exc:
        logger.warning("sentence-transformers unavailable (%s), using TF-IDF fallback.", exc)
        _active_model_name = "TF-IDF"
        return None


def _tfidf_cosine(query: str, documents: list[str]) -> list[float]:
    """TF-IDF косинусное сходство — резервный вариант."""
    from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: PLC0415
    from sklearn.metrics.pairwise import cosine_similarity        # noqa: PLC0415

    try:
        all_texts = [query] + documents
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
        matrix = vectorizer.fit_transform(all_texts)
        sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
        return [max(0.0, float(s)) for s in sims]
    except Exception as exc:
        logger.warning("TF-IDF also failed: %s", exc)
        return [0.0] * len(documents)


class EmbeddingService:
    """
    Единая точка входа для семантического сходства.
    Использует BERT если доступен, иначе TF-IDF.
    """

    @staticmethod
    def encode(texts: list[str]) -> NDArray[np.float32]:
        """Возвращает матрицу нормализованных эмбеддингов (N × dim)."""
        model = _try_load_bert()
        if model is not None:
            vectors = model.encode(
                texts,
                batch_size=32,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return np.array(vectors, dtype=np.float32)

        # TF-IDF fallback — возвращаем плотные векторы через SVD
        from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: PLC0415
        from sklearn.decomposition import TruncatedSVD                # noqa: PLC0415

        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
        sparse = vectorizer.fit_transform(texts)
        n_components = min(128, sparse.shape[1] - 1, sparse.shape[0] - 1)
        if n_components < 1:
            return np.zeros((len(texts), 128), dtype=np.float32)
        svd = TruncatedSVD(n_components=n_components, random_state=42)
        dense = svd.fit_transform(sparse).astype(np.float32)
        # Нормализуем для корректного dot-product как cosine
        norms = np.linalg.norm(dense, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        return dense / norms

    @staticmethod
    def cosine_similarities(query: str, documents: list[str]) -> list[float]:
        """
        Возвращает список косинусных сходств query и каждого документа.
        Автоматически выбирает BERT или TF-IDF.
        """
        if not query.strip() or not documents:
            return [0.0] * len(documents)

        model = _try_load_bert()

        if model is not None:
            try:
                all_texts = [query] + documents
                embeddings = EmbeddingService.encode(all_texts)
                query_vec = embeddings[0]
                doc_vecs = embeddings[1:]
                sims = (doc_vecs @ query_vec).tolist()
                return [max(0.0, float(s)) for s in sims]
            except Exception as exc:
                logger.warning("BERT similarity failed, falling back to TF-IDF: %s", exc)

        # TF-IDF fallback
        return _tfidf_cosine(query, documents)

    @staticmethod
    def backend_name() -> str:
        """Возвращает название активного бэкенда для логирования."""
        _try_load_bert()  # ensure loaded
        return _active_model_name
