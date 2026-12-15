"""Live analytics and query audit log API endpoints."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter

from src.api.documents import get_ingestion_service
from src.core.config import get_settings
from src.services.analytics import AnalyticsService, AnalyticsSummary

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@lru_cache
def get_analytics_service() -> AnalyticsService:
    """Return a cached AnalyticsService instance."""
    return AnalyticsService(settings=get_settings())


@router.get("", response_model=AnalyticsSummary)
async def get_analytics_summary() -> AnalyticsSummary:
    """Return live document, chunk, query, confidence, and audit log telemetry."""
    analytics = get_analytics_service()
    ingestion = get_ingestion_service()
    return analytics.get_summary(ingestion)
