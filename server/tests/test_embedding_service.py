"""Unit-тесты для EmbeddingService."""

import pytest
import numpy as np
from app.services.embedding_service import EmbeddingService


class TestCosineSimliarities:
    def test_returns_list_of_floats(self):
        query = "Python developer with experience in web development"
        docs = ["Python FastAPI developer", "Java Spring developer"]
        sims = EmbeddingService.cosine_similarities(query, docs)
        assert isinstance(sims, list)
        assert len(sims) == 2
        assert all(isinstance(s, float) for s in sims)

    def test_similar_texts_higher_score(self):
        query = "Python FastAPI backend разработчик"
        docs = [
            "Python разработчик FastAPI Django",  # similar
            "iOS мобильная разработка Swift UIKit",  # different
        ]
        sims = EmbeddingService.cosine_similarities(query, docs)
        assert sims[0] > sims[1]

    def test_scores_are_non_negative(self):
        sims = EmbeddingService.cosine_similarities(
            "test query", ["doc one", "doc two"]
        )
        assert all(s >= 0.0 for s in sims)

    def test_empty_query(self):
        sims = EmbeddingService.cosine_similarities("", ["doc"])
        assert sims == [0.0]

    def test_empty_documents(self):
        sims = EmbeddingService.cosine_similarities("query", [])
        assert sims == []


class TestEncode:
    def test_returns_numpy_array(self):
        result = EmbeddingService.encode(["test text"])
        assert isinstance(result, np.ndarray)
        assert result.shape[0] == 1

    def test_multiple_texts(self):
        result = EmbeddingService.encode(["text one", "text two", "text three"])
        assert result.shape[0] == 3

    def test_embeddings_are_normalized(self):
        result = EmbeddingService.encode(["test text"])
        norm = np.linalg.norm(result[0])
        assert abs(norm - 1.0) < 0.1  # approximately unit norm


class TestBackendName:
    def test_returns_string(self):
        name = EmbeddingService.backend_name()
        assert isinstance(name, str)
        assert len(name) > 0
