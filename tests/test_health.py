"""Automated tests for system health and dashboard shell routes."""

from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    """Verify /api/health returns 200 OK and expected metadata fields."""
    response = client.get("/api/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app_name"] == "AI College Knowledge Assistant"
    assert payload["phase"] >= 2
    assert "timestamp" in payload
    assert isinstance(payload["raw_documents_count"], int)
    assert payload["raw_documents_count"] >= 4
    assert payload["indexed_documents_count"] >= 4
    assert payload["total_chunks_count"] >= 4


def test_dashboard_html_renders() -> None:
    """Verify the root route serves the SaaS dashboard HTML shell."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "AI College Knowledge Assistant" in response.text
    assert "Chat Assistant" in response.text
    assert "Knowledge Base Manager" in response.text
    assert "Academic Calculators" in response.text
    assert "Analytics &amp; Logs" in response.text or "Analytics & Logs" in response.text
