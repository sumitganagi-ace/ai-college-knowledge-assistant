"""Automated tests for Academic Tools, Countdowns, and Live Analytics APIs."""

from datetime import date
from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_sgpa_and_cgpa_calculators() -> None:
    """Verify credit-weighted SGPA, CGPA, and dual percentage formulas."""
    sgpa_res = client.post(
        "/api/tools/sgpa",
        json={
            "courses": [
                {"course_name": "ML", "credits": 4, "grade": "O"},
                {"course_name": "DL", "credits": 4, "grade": "A+"},
                {"course_name": "NLP", "credits": 2, "grade": "A"},
            ]
        },
    )
    assert sgpa_res.status_code == 200
    s_data = sgpa_res.json()
    # (4*10 + 4*9 + 2*8) / 10 = 92 / 10 = 9.20
    assert s_data["sgpa"] == 9.2
    assert s_data["total_credits"] == 10.0
    assert s_data["earned_credits"] == 10.0
    assert s_data["percentage_deducted"] == 84.5
    assert s_data["percentage_factor"] == 87.4

    cgpa_res = client.post(
        "/api/tools/cgpa",
        json={
            "semesters": [
                {"semester": 1, "credits": 20, "sgpa": 8.0},
                {"semester": 2, "credits": 20, "sgpa": 9.0},
            ]
        },
    )
    assert cgpa_res.status_code == 200
    c_data = cgpa_res.json()
    assert c_data["cgpa"] == 8.5
    assert c_data["total_credits"] == 40.0
    assert c_data["percentage_deducted"] == 77.5


def test_attendance_eligibility_thresholds() -> None:
    """Verify 75% and 85% attendance calculations for deficit and surplus states."""
    # Deficit case: 30/50 = 60% (<65% detained risk)
    low_res = client.post(
        "/api/tools/attendance",
        json={"attended_classes": 30, "total_classes": 50},
    )
    assert low_res.status_code == 200
    low = low_res.json()
    assert low["current_percentage"] == 60.0
    assert "Detained Risk" in low["status"]
    # (30 + x) / (50 + x) >= 0.75 -> 30 + x >= 37.5 + 0.75x -> 0.25x >= 7.5 -> x = 30
    assert low["needed_for_75"] == 30
    assert low["safe_bunks_75"] == 0

    # Surplus case: 45/50 = 90% (85%+ distinction eligible)
    high_res = client.post(
        "/api/tools/attendance",
        json={"attended_classes": 45, "total_classes": 50},
    )
    assert high_res.status_code == 200
    high = high_res.json()
    assert high["current_percentage"] == 90.0
    assert "Distinction" in high["status"]
    assert high["needed_for_75"] == 0
    assert high["safe_bunks_75"] == 10
    assert high["safe_bunks_85"] == 2

    # Invalid attended > total
    bad_res = client.post(
        "/api/tools/attendance",
        json={"attended_classes": 55, "total_classes": 50},
    )
    assert bad_res.status_code == 400


def test_exam_countdowns_and_live_analytics() -> None:
    """Verify exam countdown parsing and live analytics logging after chat queries."""
    cd_res = client.get("/api/tools/countdowns", params={"reference_date": "2026-12-15"})
    assert cd_res.status_code == 200
    items = cd_res.json()
    assert len(items) >= 6
    am501 = next(item for item in items if item.get("course_code") == "22AM501")
    assert am501["date"] == "2026-12-18"
    assert am501["days_remaining"] == 3
    assert am501["status"] == "Upcoming"

    before = client.get("/api/analytics").json()
    # Trigger one grounded query and one guardrail query
    client.post(
        "/api/chat",
        json={"question": "What is the minimum attendance requirement for End-Semester exams?"},
    )
    client.post(
        "/api/chat",
        json={"question": "What is the recipe for saffron biryani in the Mars colony cafeteria?"},
    )

    after = client.get("/api/analytics").json()
    assert after["total_queries"] >= before["total_queries"] + 2
    assert after["grounded_queries"] >= before["grounded_queries"] + 1
    assert after["guardrail_triggers"] >= before["guardrail_triggers"] + 1
    assert after["total_documents"] >= 4
    assert after["total_chunks"] >= 4
    assert after["avg_confidence"] > 0.0
    assert len(after["recent_logs"]) >= 2
