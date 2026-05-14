"""Проверки контракта API резюме (без внешних сетей)."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_analyze_returns_embedding_backend():
    files = {
        "file": (
            "sample.txt",
            b"\n\nPython developer\nSkills: Python, FastAPI, PostgreSQL\n",
            "text/plain",
        )
    }
    r = client.post("/resume/analyze", files=files)
    assert r.status_code == 200
    data = r.json()
    assert "embedding_backend" in data
    assert isinstance(data["embedding_backend"], str)
    assert len(data["embedding_backend"]) > 0
    assert "analysis" in data
