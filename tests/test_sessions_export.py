"""Automated tests for SQLite session persistence and Markdown study brief export."""

from pathlib import Path
from fastapi.testclient import TestClient

from src.api import chat as chat_api
from src.main import app
from src.services.chat_store import SQLiteChatStore


def test_sqlite_session_persistence_and_study_brief_export(tmp_path: Path, monkeypatch) -> None:
    """Verify sessions persist across chat queries, support switching/clearing, and export .md briefs."""
    test_store = SQLiteChatStore(db_path=tmp_path / "test_assistant.db")
    monkeypatch.setattr(chat_api, "get_chat_store", lambda: test_store)

    client = TestClient(app)

    # 1. Create a fresh session
    create_res = client.post(
        "/api/chat/sessions",
        json={"title": "New Academic Session", "department_scope": "AIML", "semester_scope": "5"},
    )
    assert create_res.status_code == 201
    session_id = create_res.json()["id"]

    # 2. Send a grounded query bound to that session
    chat_res = client.post(
        "/api/chat",
        json={
            "question": "What is the minimum attendance requirement for End-Semester exams?",
            "department": "AIML",
            "semester": "5",
            "session_id": session_id,
        },
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["session_id"] == session_id

    # 3. Verify session listing & auto-title update
    list_res = client.get("/api/chat/sessions")
    assert list_res.status_code == 200
    sessions = list_res.json()
    assert len(sessions) == 1
    assert sessions[0]["id"] == session_id
    assert sessions[0]["message_count"] == 2
    assert "minimum attendance" in sessions[0]["title"].lower()

    # 4. Verify session detail restores both messages & citations
    detail_res = client.get(f"/api/chat/sessions/{session_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["role"] == "assistant"
    assert len(detail["messages"][1]["citations"]) >= 1

    # 5. Export Study Brief (.md)
    export_res = client.get("/api/chat/export", params={"session_id": session_id})
    assert export_res.status_code == 200
    assert "text/markdown" in export_res.headers["content-type"]
    assert f'study_brief_{session_id}.md' in export_res.headers["content-disposition"]
    brief = export_res.text
    assert "# Study Brief:" in brief
    assert "## Q&A Transcript" in brief
    assert "## Cited Sources & Verified Excerpts" in brief
    assert "75%" in brief

    # 6. Delete single session & clear history
    del_res = client.delete(f"/api/chat/sessions/{session_id}")
    assert del_res.status_code == 200
    assert client.get("/api/chat/sessions").json() == []

    # Export when empty returns 404
    empty_export = client.get("/api/chat/export")
    assert empty_export.status_code == 404
