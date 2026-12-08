"""Regression tests for issues found in the browser walkthrough of Modules 3 and 4.

- An HR termination picked from the "Company decision" reasons is not a voluntary exit (3.2.1, 3.2.3).
- Module 4 allocation demos stay out of the Module 3 scenario list, and the reverse (3.2.5, 4.2.3).
- The old-format seeded scenario shows real numbers in the list, not NaN (3.2.5).
- My Career Map names a catalog course for each skill to learn (3.2.4 + 2.2.4).
"""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_demo_walkthrough_fixes.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

import math  # noqa: E402
from datetime import date  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.analytics.dashboard_service import _reason_category  # noqa: E402
from app.modules.analytics.models import SavedScenario  # noqa: E402
from app.modules.core_hr.models import Employee  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield


client = TestClient(app)
ADMIN = "marcus.vance@enterprise-hrm.local"
EMPLOYEE = "alex.rivera@enterprise-hrm.local"


def _headers(email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


# --- Who decided the exit --------------------------------------------------------------


@pytest.mark.parametrize(
    ("reason", "category"),
    [
        ("Position Eliminated", "involuntary"),
        ("End of Fixed-Term Contract", "involuntary"),
        ("Layoff / Redundancy", "involuntary"),
        ("PerformanceSeparation", "involuntary"),  # seed spelling
        ("Personal Reasons", "voluntary"),
        ("Retirement", "voluntary"),
        ("Not recorded", "unknown"),
        ("Moved abroad", "voluntary"),  # free text from older records -> keyword fallback
    ],
)
def test_listed_reasons_decide_the_exit_category(reason, category):
    assert _reason_category(reason) == category


def test_hr_termination_with_company_reason_counts_as_company_decision():
    hr = _headers(ADMIN)
    with SessionLocal() as db:
        emp = db.scalar(
            select(Employee).where(Employee.status == "ACTIVE", Employee.employee_code != "EMP-0004")
            .order_by(Employee.id.desc())
        )
        emp_id, hire_date = emp.id, emp.hire_date
    res = client.patch(
        f"/api/v1/core-hr/employees/{emp_id}",
        headers=hr,
        json={"status": "TERMINATED", "termination_reason": "Position Eliminated",
              "termination_date": max(hire_date, date.today()).isoformat()},
    )
    assert res.status_code == 200, res.text

    body = client.get("/api/v1/analytics/dashboard?months=12", headers=hr).json()
    rows = {r["reason"]: r["category"] for r in body["exit_reasons"]}
    assert rows.get("Position eliminated") == "involuntary"


# --- Shared SavedScenario table ----------------------------------------------------------


def test_allocation_demos_are_not_listed_or_opened_as_scenarios():
    hr = _headers(ADMIN)
    names = [s["name"] for s in client.get("/api/v1/analytics/scenarios", headers=hr).json()]
    assert names and not any(n.startswith("Demo · ") for n in names)
    with SessionLocal() as db:
        alloc_id = db.scalar(select(SavedScenario.id).where(SavedScenario.name.like("Demo%allocation")))
    assert client.get(f"/api/v1/analytics/scenarios/{alloc_id}", headers=hr).status_code == 404


def test_workforce_allocation_lists_only_allocation_records():
    labels = [
        s["label"]
        for s in client.get("/api/v1/ai/decision-support/workforce/subjects", headers=_headers(ADMIN)).json()
    ]
    assert "Demo · Engineering weekly allocation" in labels
    assert "Demo · Incomplete allocation (missing capacity data)" in labels
    assert not any(label.startswith("FY2027") for label in labels)


def test_legacy_seed_scenario_lists_numeric_headline():
    saved = client.get("/api/v1/analytics/scenarios", headers=_headers(ADMIN)).json()
    legacy = next(s for s in saved if s["name"].startswith("FY2027"))
    assert legacy["converted_from_legacy"] is True
    for key in ("cost_delta", "net_effect"):
        value = legacy["headline"][key]
        assert isinstance(value, (int, float)) and math.isfinite(value)


# --- My Career Map course links ----------------------------------------------------------


def test_career_map_names_a_catalog_course_to_learn_from():
    me = client.get("/api/v1/analytics/skills/me", headers=_headers(EMPLOYEE)).json()
    courses = {item["skill"]: item["course"] for item in me["learn_next"]}
    assert courses["SQL & Data Modeling"] == "SQL and Data Modeling Lab"
    assert courses["TypeScript & React"] == "TypeScript and React Workshop"
