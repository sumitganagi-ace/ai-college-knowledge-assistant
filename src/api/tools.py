"""Academic calculators, attendance tracker, and exam countdown API endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from src.core.config import get_settings
from src.services.academic_tools import (
    AttendanceRequest,
    AttendanceResult,
    CGPARequest,
    CGPAResult,
    CountdownItem,
    SGPARequest,
    SGPAResult,
    calculate_cgpa,
    calculate_sgpa,
    evaluate_attendance,
    get_exam_countdowns,
)

router = APIRouter(prefix="/api/tools", tags=["academic-tools"])


@router.post("/sgpa", response_model=SGPAResult)
async def compute_sgpa(payload: SGPARequest) -> SGPAResult:
    """Compute credit-weighted SGPA and equivalent percentage."""
    return calculate_sgpa(payload.courses)


@router.post("/cgpa", response_model=CGPAResult)
async def compute_cgpa(payload: CGPARequest) -> CGPAResult:
    """Compute cumulative CGPA across semesters and equivalent percentage."""
    return calculate_cgpa(payload.semesters)


@router.post("/attendance", response_model=AttendanceResult)
async def compute_attendance(payload: AttendanceRequest) -> AttendanceResult:
    """Evaluate attendance eligibility against 75% and 85% thresholds."""
    try:
        return evaluate_attendance(payload.attended_classes, payload.total_classes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/countdowns", response_model=list[CountdownItem])
async def list_exam_countdowns(
    reference_date: date | None = Query(default=None),
) -> list[CountdownItem]:
    """Return structured exam and academic deadline countdown items."""
    settings = get_settings()
    return get_exam_countdowns(settings.raw_data_dir, reference_date=reference_date)
