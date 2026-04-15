"""FastAPI endpoint tests."""

from unittest.mock import MagicMock, patch

from schema import Citation, PolicyResponse

# Mock Pipeline before importing server (server.py creates Pipeline at import time)
_mock_pipeline = MagicMock()
_mock_response = PolicyResponse(
    query_id="test1234",
    question="test question",
    answer="Physical therapy is covered for 30 visits per year.",
    citations=[Citation(doc_title="Test Doc", section="Benefits", doc_id="POL-001")],
    confidence=0.92,
    plan_type_scope="medicare_advantage",
)
_mock_pipeline.run.return_value = _mock_response

with patch("server.Pipeline", return_value=_mock_pipeline), \
     patch("server.VectorStore"):
    from server import app

from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_query_returns_policy_response():
    with patch("server._get_pipeline", return_value=_mock_pipeline):
        response = client.post("/query", json={"question": "What is PT coverage?"})
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "citations" in data
    assert "confidence" in data


def test_query_missing_question_returns_422():
    response = client.post("/query", json={})
    assert response.status_code == 422
