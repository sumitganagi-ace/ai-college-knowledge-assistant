"""Live query analytics, confidence tracking, and audit log telemetry."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from src.core.config import Settings, get_settings
from src.services.ingestion import IngestionService

MAX_RECENT_LOGS = 50


class QueryLogEntry(BaseModel):
    """Single RAG query audit record."""

    timestamp: str
    question: str
    department_scope: str
    semester_scope: str
    grounded: bool
    confidence: float
    citation_count: int
    top_source: str | None = None
    latency_ms: float


class AnalyticsSummary(BaseModel):
    """Aggregate live telemetry served to the Analytics & Logs dashboard."""

    total_documents: int
    total_chunks: int
    total_queries: int
    grounded_queries: int
    guardrail_triggers: int
    avg_confidence: float
    recent_logs: list[QueryLogEntry]


class AnalyticsService:
    """Persists query logs and computes live RAG performance telemetry."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.settings.vector_store_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.settings.vector_store_dir / "analytics_logs.json"
        self._logs: list[QueryLogEntry] = []
        self._total_queries: int = 0
        self._grounded_queries: int = 0
        self._guardrail_triggers: int = 0
        self._confidence_sum: float = 0.0
        self._load()

    def _load(self) -> None:
        if not self.log_path.exists():
            return
        try:
            data = json.loads(self.log_path.read_text(encoding="utf-8"))
            self._total_queries = int(data.get("total_queries", 0))
            self._grounded_queries = int(data.get("grounded_queries", 0))
            self._guardrail_triggers = int(data.get("guardrail_triggers", 0))
            self._confidence_sum = float(data.get("confidence_sum", 0.0))
            self._logs = [QueryLogEntry(**entry) for entry in data.get("recent_logs", [])]
        except (json.JSONDecodeError, ValueError):
            self._logs = []

    def _save(self) -> None:
        payload = {
            "total_queries": self._total_queries,
            "grounded_queries": self._grounded_queries,
            "guardrail_triggers": self._guardrail_triggers,
            "confidence_sum": self._confidence_sum,
            "recent_logs": [entry.model_dump() for entry in self._logs[:MAX_RECENT_LOGS]],
        }
        self.log_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def record_query(
        self,
        question: str,
        department_scope: str,
        semester_scope: str,
        grounded: bool,
        confidence: float,
        citation_count: int,
        top_source: str | None,
        latency_ms: float,
    ) -> QueryLogEntry:
        """Record a completed RAG query and update aggregate counters."""
        entry = QueryLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            question=question,
            department_scope=department_scope,
            semester_scope=semester_scope,
            grounded=grounded,
            confidence=round(confidence, 3),
            citation_count=citation_count,
            top_source=top_source,
            latency_ms=round(latency_ms, 2),
        )
        self._total_queries += 1
        if grounded:
            self._grounded_queries += 1
            self._confidence_sum += confidence
        else:
            self._guardrail_triggers += 1

        self._logs.insert(0, entry)
        self._logs = self._logs[:MAX_RECENT_LOGS]
        self._save()
        return entry

    def get_summary(self, ingestion_service: IngestionService) -> AnalyticsSummary:
        """Build live analytics snapshot combining KB stats and query metrics."""
        kb = ingestion_service.list_documents()
        avg_conf = (
            round(self._confidence_sum / self._grounded_queries, 3)
            if self._grounded_queries > 0
            else 0.0
        )
        return AnalyticsSummary(
            total_documents=kb.total_documents,
            total_chunks=kb.total_chunks,
            total_queries=self._total_queries,
            grounded_queries=self._grounded_queries,
            guardrail_triggers=self._guardrail_triggers,
            avg_confidence=avg_conf,
            recent_logs=self._logs[:25],
        )
