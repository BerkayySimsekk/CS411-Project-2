"""Module 3 feature 3.2.1 — HR Analytics Dashboard: access, consistency, privacy."""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_analytics_dashboard.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.analytics.dashboard_service import build_dashboard  # noqa: E402
from app.modules.core_hr.models import Employee  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield


client = TestClient(app)

ADMIN = "marcus.vance@enterprise-hrm.local"
MANAGER = "sarah.chen@enterprise-hrm.local"
EMPLOYEE = "alex.rivera@enterprise-hrm.local"


def _headers(email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _kpi(body: dict, key: str) -> dict:
    return next(k for k in body["kpis"] if k["key"] == key)


@pytest.mark.parametrize("email", [MANAGER, EMPLOYEE])
def test_only_hr_admin_can_open_dashboard(email):
    headers = _headers(email)
    assert client.get("/api/v1/analytics/dashboard", headers=headers).status_code == 403
    assert client.get("/api/v1/analytics/dashboard/export.csv", headers=headers).status_code == 403


def test_rejects_unsupported_period():
    res = client.get("/api/v1/analytics/dashboard?months=5", headers=_headers(ADMIN))
    assert res.status_code == 400


def test_dashboard_figures_are_consistent():
    res = client.get("/api/v1/analytics/dashboard?months=24", headers=_headers(ADMIN))
    assert res.status_code == 200, res.text
    body = res.json()

    assert len(body["kpis"]) == 6
    assert len(body["monthly"]) == 24

    headcount = _kpi(body, "headcount")["value"]
    assert headcount == body["company_row"]["headcount"]
    assert headcount == sum(r["headcount"] for r in body["department_rows"])
    assert body["monthly"][-1]["headcount"] == headcount

    exits = sum(m["exits"] for m in body["monthly"])
    assert exits == body["company_row"]["exits"]
    assert exits == sum(r["exits"] for r in body["department_rows"])
    assert exits == sum(r["count"] for r in body["exit_reasons"])

    hires = sum(m["hires"] for m in body["monthly"])
    assert hires == _kpi(body, "hires")["value"]

    counts = [r["count"] for r in body["exit_reasons"]]
    assert counts == sorted(counts, reverse=True)

    funnel = [s["count"] for s in body["recruitment"]["funnel"]]
    assert funnel == sorted(funnel, reverse=True)
    assert funnel[0] == body["recruitment"]["applicants"]


def test_department_filter_matches_table_row():
    headers = _headers(ADMIN)
    all_body = client.get("/api/v1/analytics/dashboard", headers=headers).json()
    row = max(all_body["department_rows"], key=lambda r: r["headcount"])

    res = client.get(f"/api/v1/analytics/dashboard?department_id={row['department_id']}", headers=headers)
    body = res.json()
    assert body["department"]["id"] == row["department_id"]
    assert _kpi(body, "headcount")["value"] == row["headcount"]
    assert _kpi(body, "turnover")["value"] == row["turnover_pct"]
    assert sum(m["exits"] for m in body["monthly"]) == row["exits"]


def test_rehire_keeps_the_earlier_exit():
    """Turnover reads job_history, so reactivating someone must not erase their exit."""
    with SessionLocal() as db:
        before = build_dashboard(db, months=24)
        leaver = db.query(Employee).filter(Employee.status == "TERMINATED").first()
        leaver.status = "ACTIVE"
        leaver.termination_date = None
        leaver.termination_reason = None
        db.commit()
        try:
            after = build_dashboard(db, months=24)
            assert after.company_row.exits == before.company_row.exits
        finally:
            db.rollback()
            seed_database(reset=True)


def test_csv_export_has_aggregates_only():
    headers = _headers(ADMIN)
    res = client.get("/api/v1/analytics/dashboard/export.csv?months=12", headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert "attachment" in res.headers["content-disposition"]
    text = res.text
    assert "kpi,Headcount" in text
    with SessionLocal() as db:
        names = [f"{e.first_name} {e.last_name}" for e in db.query(Employee).all()]
        emails = [e.email for e in db.query(Employee).all()]
    assert not any(n in text for n in names)
    assert not any(e in text for e in emails)
