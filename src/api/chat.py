"""Grounded RAG chat API endpoints with live analytics telemetry."""

from __future__ import annotations

import time
from functools import lru_cache

from fastapi import APIRouter

from src.api.analytics import get_analytics_service
from src.api.documents import get_ingestion_service
from src.core.config import get_settings
from src.services.rag_engine import ChatQueryRequest, ChatQueryResponse, RAGEngine

router = APIRouter(prefix="/api", tags=["chat"])


@lru_cache
def get_rag_engine() -> RAGEngine:
    """Return a cached RAGEngine bound to the IngestionService."""
    return RAGEngine(
        ingestion_service=get_ingestion_service(),
        settings=get_settings(),
    )


@router.post("/chat", response_model=ChatQueryResponse)
async def chat_query(payload: ChatQueryRequest) -> ChatQueryResponse:
    """Answer a student/faculty question strictly from indexed documents with citations."""
    started = time.perf_counter()
    engine = get_rag_engine()
    response = engine.answer_query(payload)
    latency_ms = (time.perf_counter() - started) * 1000.0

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
