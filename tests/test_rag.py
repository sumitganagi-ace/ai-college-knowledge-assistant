"""Automated tests for Hybrid Vector Store, Grounded RAG Engine, and /api/chat."""

from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_chat_grounded_attendance_query_returns_citations() -> None:
    """Verify POST /api/chat retrieves regulations and includes exact [Source, Page X] citations."""
    response = client.post(
        "/api/chat",
        json={
            "question": "What is the minimum attendance requirement for End-Semester exams and condonation?",
            "department": "all",
            "semester": "all",
            "top_k": 4,
        },
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["grounded"] is True
    assert payload["confidence"] > 0.2
    assert "75%" in payload["answer"]
    assert len(payload["citations"]) >= 1

    top_cit = payload["citations"][0]
    assert top_cit["source"] in {"academic_regulations.md", "campus_quick_reference.md"}
    assert top_cit["page"] >= 1
    assert f"[{top_cit['source']}, Page {top_cit['page']}]" in payload["answer"]
    assert len(top_cit["snippet"]) > 20


def test_chat_department_and_semester_scoping() -> None:
    """Verify department/semester filters retrieve AIML Sem 5 syllabus courses accurately."""
    response = client.post(
        "/api/chat",
        json={
            "question": "Who is the faculty coordinator for 22AM503 Natural Language Processing?",
            "department": "AIML",
            "semester": "5",
            "top_k": 3,
        },
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["grounded"] is True
    assert "aiml_syllabus_sem5.md" in {c["source"] for c in payload["citations"]}
    assert "Meera Iyer" in payload["answer"] or "22AM503" in payload["answer"]


def test_chat_hallucination_guardrail_for_unavailable_info() -> None:
    """Verify strict guardrail refuses queries with no supporting corpus evidence."""
    response = client.post(
        "/api/chat",
        json={
            "question": "What is the secret Wi-Fi router password for the astrophysics observatory?",
            "department": "all",
            "semester": "all",
            "top_k": 4,
        },
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["grounded"] is False
    assert payload["confidence"] == 0.0
    assert payload["citations"] == []
    assert "could not find verified information" in payload["answer"].lower()
