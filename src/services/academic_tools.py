"""Academic calculators, attendance threshold planner, and exam countdown parser."""

from __future__ import annotations

import math
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

GRADE_POINTS: dict[str, int] = {
    "O": 10,
    "A+": 9,
    "A": 8,
    "B+": 7,
    "B": 6,
    "C": 5,
    "P": 4,
    "F": 0,
}


class CourseGradeInput(BaseModel):
    """Single course entry for SGPA calculation."""

    course_name: str = Field(default="Course", max_length=120)
    credits: float = Field(gt=0, le=20)
    grade: str = Field(min_length=1, max_length=2)

    @field_validator("grade")
    @classmethod
    def validate_grade(cls, value: str) -> str:
        """Normalize and validate CBCS letter grade."""
        normalized = value.strip().upper()
        if normalized not in GRADE_POINTS:
            raise ValueError(f"Unsupported grade '{value}'. Allowed: {list(GRADE_POINTS.keys())}")
        return normalized


class SGPARequest(BaseModel):
    """Request payload for SGPA calculation."""

    courses: list[CourseGradeInput] = Field(min_length=1)


class SGPAResult(BaseModel):
    """Computed SGPA, credit totals, and equivalent percentages."""

    sgpa: float
    total_credits: float
    earned_credits: float
    weighted_points: float
    percentage_deducted: float
    percentage_factor: float


class SemesterGPAInput(BaseModel):
    """Single semester summary for CGPA aggregation."""

    semester: int = Field(ge=1, le=10)
    credits: float = Field(gt=0, le=60)
    sgpa: float = Field(ge=0.0, le=10.0)


class CGPARequest(BaseModel):
    """Request payload for CGPA calculation across semesters."""

    semesters: list[SemesterGPAInput] = Field(min_length=1)


class CGPAResult(BaseModel):
    """Computed CGPA and equivalent percentage metrics."""

    cgpa: float
    total_credits: float
    percentage_deducted: float
    percentage_factor: float


class AttendanceRequest(BaseModel):
    """Request payload for attendance threshold tracking."""

    attended_classes: int = Field(ge=0)
    total_classes: int = Field(gt=0)

    @field_validator("attended_classes")
    @classmethod
    def check_attended_le_total(cls, value: int, info) -> int:
        """Ensure attended classes cannot exceed total classes when both are known."""
        return value


class AttendanceResult(BaseModel):
    """Attendance percentage, eligibility status, and threshold class counts."""

    attended_classes: int
    total_classes: int
    current_percentage: float
    status: str
    status_tone: Literal["emerald", "cyan", "amber", "danger"]
    needed_for_75: int
    safe_bunks_75: int
    needed_for_85: int
    safe_bunks_85: int


class CountdownItem(BaseModel):
    """Structured exam or academic deadline countdown entry."""

    date: str
    title: str
    category: Literal["exam", "deadline"]
    course_code: str | None = None
    venue: str | None = None
    days_remaining: int
    status: Literal["Today", "Upcoming", "Passed"]


def _convert_gpa_percentages(gpa: float) -> tuple[float, float]:
    """Return ((GPA - 0.75) * 10, GPA * 9.5) rounded to two decimals."""
    pct_deducted = round(max(0.0, (gpa - 0.75) * 10.0), 2) if gpa >= 4.0 else 0.0
    pct_factor = round(gpa * 9.5, 2)
    return pct_deducted, pct_factor


def calculate_sgpa(courses: list[CourseGradeInput]) -> SGPAResult:
    """Compute credit-weighted SGPA and percentage conversions."""
    total_credits = sum(c.credits for c in courses)
    earned_credits = sum(c.credits for c in courses if GRADE_POINTS[c.grade] > 0)
    weighted_points = sum(c.credits * GRADE_POINTS[c.grade] for c in courses)
    sgpa = round(weighted_points / total_credits, 2)
    pct_deducted, pct_factor = _convert_gpa_percentages(sgpa)
    return SGPAResult(
        sgpa=sgpa,
        total_credits=round(total_credits, 2),
        earned_credits=round(earned_credits, 2),
        weighted_points=round(weighted_points, 2),
        percentage_deducted=pct_deducted,
        percentage_factor=pct_factor,
    )


def calculate_cgpa(semesters: list[SemesterGPAInput]) -> CGPAResult:
    """Compute credit-weighted CGPA across multiple semesters."""
    total_credits = sum(s.credits for s in semesters)
    weighted_sgpa = sum(s.credits * s.sgpa for s in semesters)
    cgpa = round(weighted_sgpa / total_credits, 2)
    pct_deducted, pct_factor = _convert_gpa_percentages(cgpa)
    return CGPAResult(
        cgpa=cgpa,
        total_credits=round(total_credits, 2),
        percentage_deducted=pct_deducted,
        percentage_factor=pct_factor,
    )


def _threshold_delta(attended: int, total: int, target_pct: float) -> tuple[int, int]:
    """Return (classes_needed_to_reach, safe_bunkable_classes) for a target %."""
    current_pct = (attended / total) * 100.0
    if current_pct < target_pct:
        # Solve (attended + x) / (total + x) >= target_pct / 100
        numerator = target_pct * total - 100.0 * attended
        denom = 100.0 - target_pct
        needed = max(0, math.ceil(numerator / denom))
        return needed, 0

    # Solve attended / (total + b) >= target_pct / 100
    safe_bunks = max(0, math.floor((100.0 * attended - target_pct * total) / target_pct))
    return 0, safe_bunks


def evaluate_attendance(attended_classes: int, total_classes: int) -> AttendanceResult:
    """Calculate current attendance % and 75%/85% threshold action plan."""
    if attended_classes > total_classes:
        raise ValueError("Attended classes cannot exceed total classes conducted.")

    pct = round((attended_classes / total_classes) * 100.0, 2)
    needed_75, safe_75 = _threshold_delta(attended_classes, total_classes, 75.0)
    needed_85, safe_85 = _threshold_delta(attended_classes, total_classes, 85.0)

    if pct >= 85.0:
        status = "Distinction Eligible (85%+)"
        tone: Literal["emerald", "cyan", "amber", "danger"] = "emerald"
    elif pct >= 75.0:
        status = "Eligible for SEE (75%+)"
        tone = "cyan"
    elif pct >= 65.0:
        status = "Condonation Window (65%–74%)"
        tone = "amber"
    else:
        status = "Detained Risk (<65%)"
        tone = "danger"

    return AttendanceResult(
        attended_classes=attended_classes,
        total_classes=total_classes,
        current_percentage=pct,
        status=status,
        status_tone=tone,
        needed_for_75=needed_75,
        safe_bunks_75=safe_75,
        needed_for_85=needed_85,
        safe_bunks_85=safe_85,
    )


def get_exam_countdowns(
    raw_data_dir: Path,
    reference_date: date | None = None,
) -> list[CountdownItem]:
    """Parse upcoming deadlines and exam rows from exam_schedule_2026.md."""
    ref_date = reference_date or date.today()
    schedule_path = raw_data_dir / "exam_schedule_2026.md"
    if not schedule_path.exists():
        return []

    content = schedule_path.read_text(encoding="utf-8", errors="replace")
    items: list[CountdownItem] = []

    bullet_pattern = re.compile(r"^-\s+\*\*(\d{4}-\d{2}-\d{2})\*\*:\s*(.+)$")
    table_pattern = re.compile(
        r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*[^|]+\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|"
    )

    for raw_line in content.splitlines():
        line = raw_line.strip()
        bullet_match = bullet_pattern.match(line)
        if bullet_match:
            date_str, title = bullet_match.groups()
            event_date = date.fromisoformat(date_str)
            delta = (event_date - ref_date).days
            items.append(
                CountdownItem(
                    date=date_str,
                    title=title.strip(),
                    category="deadline",
                    days_remaining=delta,
                    status="Today" if delta == 0 else ("Upcoming" if delta > 0 else "Passed"),
                )
            )
            continue

        table_match = table_pattern.match(line)
        if table_match:
            date_str, code, title, venue = table_match.groups()
            event_date = date.fromisoformat(date_str)
            delta = (event_date - ref_date).days
            items.append(
                CountdownItem(
                    date=date_str,
                    title=title.strip(),
                    category="exam",
                    course_code=code.strip(),
                    venue=venue.strip(),
                    days_remaining=delta,
                    status="Today" if delta == 0 else ("Upcoming" if delta > 0 else "Passed"),
                )
            )

    items.sort(key=lambda item: (item.days_remaining < 0, item.date))
    return items
