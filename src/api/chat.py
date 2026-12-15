"""Grounded RAG chat, SQLite session persistence, and Study Brief export endpoints."""

from __future__ import annotations

import time
from functools import lru_cache

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field

from src.api.analytics import get_analytics_service
from src.api.documents import get_ingestion_service
from src.core.config import get_settings
from src.services.chat_store import (
    ChatSessionDetail,
    ChatSessionSummary,
    SQLiteChatStore,
)
from src.services.rag_engine import ChatQueryRequest, ChatQueryResponse, RAGEngine

router = APIRouter(prefix="/api", tags=["chat"])


@lru_cache
def get_rag_engine() -> RAGEngine:
    """Return a cached RAGEngine bound to the IngestionService."""
    return RAGEngine(
        ingestion_service=get_ingestion_service(),
        settings=get_settings(),
    )


@lru_cache
def get_chat_store() -> SQLiteChatStore:
    """Return a cached SQLiteChatStore instance."""
    return SQLiteChatStore(db_path=get_settings().database_path)


class CreateSessionRequest(BaseModel):
    """Optional metadata when creating a new chat session."""

    title: str = Field(default="New Academic Session", max_length=120)
    department_scope: str = Field(default="all")
    semester_scope: str = Field(default="all")


class ClearSessionsResponse(BaseModel):
    """Response returned after clearing persisted chat sessions."""

    deleted_count: int


@router.get("/chat/sessions", response_model=list[ChatSessionSummary])
async def list_chat_sessions() -> list[ChatSessionSummary]:
    """List persisted chat sessions ordered by most recently updated."""
    return get_chat_store().list_sessions()


@router.post("/chat/sessions", response_model=ChatSessionSummary, status_code=status.HTTP_201_CREATED)
async def create_chat_session(payload: CreateSessionRequest | None = None) -> ChatSessionSummary:
    """Create a new persistent chat session."""
    req = payload or CreateSessionRequest()
    return get_chat_store().create_session(
        title=req.title,
        department_scope=req.department_scope,
        semester_scope=req.semester_scope,
    )


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetail)
async def get_chat_session(session_id: str) -> ChatSessionDetail:
    """Retrieve a persisted chat session and all its messages."""
    session = get_chat_store().get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return session


@router.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str) -> dict[str, bool]:
    """Delete a single persisted chat session."""
    deleted = get_chat_store().delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return {"deleted": True}


@router.delete("/chat/sessions", response_model=ClearSessionsResponse)
async def clear_chat_sessions() -> ClearSessionsResponse:
    """Clear all persisted chat sessions."""
    deleted_count = get_chat_store().clear_all_sessions()
    return ClearSessionsResponse(deleted_count=deleted_count)


@router.get("/chat/export")
async def export_study_brief(
    session_id: str | None = Query(default=None),
) -> Response:
    """Export a chat session and cited sources as a formatted Markdown Study Brief."""
    store = get_chat_store()
    target_id = session_id
    if not target_id:
        sessions = store.list_sessions(limit=1)
        if not sessions:
            raise HTTPException(status_code=404, detail="No chat sessions available to export.")
        target_id = sessions[0].id

    markdown_text = store.export_study_brief_markdown(target_id)
    if markdown_text is None:
        raise HTTPException(status_code=404, detail=f"Session '{target_id}' not found.")

    return Response(
        content=markdown_text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="study_brief_{target_id}.md"',
        },
    )


@router.post("/chat", response_model=ChatQueryResponse)
async def chat_query(payload: ChatQueryRequest) -> ChatQueryResponse:
    """Answer a student/faculty question strictly from indexed documents and persist the turn."""
    store = get_chat_store()
    session_id = payload.session_id
    if not session_id or store.get_session(session_id) is None:
        session = store.create_session(
            department_scope=payload.department,
            semester_scope=payload.semester,
        )
        session_id = session.id

    started = time.perf_counter()
    engine = get_rag_engine()
    response = engine.answer_query(payload)
    latency_ms = (time.perf_counter() - started) * 1000.0

    response.session_id = session_id

    store.append_message(
        session_id=session_id,
        role="user",
        content=payload.question,
        department_scope=payload.department,
        semester_scope=payload.semester,
    )
    store.append_message(
        session_id=session_id,
        role="assistant",
        content=response.answer,
        grounded=response.grounded,
        confidence=response.confidence,
        citations=response.citations,
        department_scope=payload.department,
        semester_scope=payload.semester,
    )

    top_source = response.citations[0].source if response.citations else None
    get_analytics_service().record_query(
        question=payload.question,
        department_scope=payload.department,
        semester_scope=payload.semester,
        grounded=response.grounded,
        confidence=response.confidence,
        citation_count=len(response.citations),
        top_source=top_source,
        latency_ms=latency_ms,
    )
    return response
