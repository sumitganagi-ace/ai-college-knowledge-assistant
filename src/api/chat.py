"""Grounded RAG chat API endpoints."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter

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
    engine = get_rag_engine()
    return engine.answer_query(payload)
