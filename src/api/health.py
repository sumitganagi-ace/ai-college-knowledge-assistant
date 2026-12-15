"""Health check and system status API endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter
from pydantic import BaseModel

from src.api.documents import get_ingestion_service
from src.core.config import get_settings

router = APIRouter(prefix="/api", tags=["system"])


class HealthResponse(BaseModel):
    """Schema for /api/health response."""

    status: str
    app_name: str
    version: str
    environment: str
    phase: int
    timestamp: str
    raw_documents_count: int
    indexed_documents_count: int
    total_chunks_count: int


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return service health, version, and indexed workspace readiness."""
    settings = get_settings()
    raw_dir = settings.raw_data_dir
    raw_count = (
        sum(1 for p in raw_dir.iterdir() if p.is_file() and not p.name.startswith("."))
        if raw_dir.exists()
        else 0
    )
    summary = get_ingestion_service().list_documents()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        phase=5,
        timestamp=datetime.now(timezone.utc).isoformat(),
        raw_documents_count=raw_count,
        indexed_documents_count=summary.total_documents,
        total_chunks_count=summary.total_chunks,
    )
