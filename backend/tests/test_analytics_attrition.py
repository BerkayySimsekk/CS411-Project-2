"""Module 3 feature 3.2.3 — attrition prediction: data prep, timing, model, access."""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_analytics_attrition.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from dataclasses import replace  # noqa: E402
from datetime import date  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.analytics import attrition_service as svc  # noqa: E402
from app.modules.analytics.attrition_ml import fit_logistic, roc_auc  # noqa: E402
from app.modules.core_hr.models import Employee, JobHistory  # noqa: E402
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


# --- ML helpers -------------------------------------------------------------


def test_logistic_regression_learns_a_simple_rule():
    x = [[v / 10.0] for v in range(-20, 21)]
    y = [1 if row[0] > 0 else 0 for row in x]
    model = fit_logistic(x, y, l2=0.01)
    assert model.weights[0] > 0
    assert model.predict_proba([1.5]) > 0.9 > 0.1 > model.predict_proba([-1.5])


def test_roc_auc_known_values():
    assert roc_auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert roc_auc([0, 1], [0.5, 0.5]) == 0.5
    assert roc_auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0


# --- Data preparation ---------------------------------------------------------


def test_performance_separations_are_left_out_of_training():
    with SessionLocal() as db:
        data = svc._load(db, date.today())
        ts = svc.build_training_set(data)
        dismissed = {
            e.id
            for e in db.query(Employee).filter(Employee.termination_reason == "PerformanceSeparation").all()
        }
        terminated = db.query(Employee).filter(Employee.status == "TERMINATED").count()

    assert dismissed, "seed should contain performance separations"
    training_ids = {r.employee_id for r in ts.rows}
    assert dismissed.isdisjoint(training_ids)
    assert set(ts.excluded_ids) == dismissed
    assert sum(r.label for r in ts.rows) == terminated - len(dismissed)


def test_leaver_features_are_calculated_at_the_leaving_date():
    with SessionLocal() as db:
        leaver = (
            db.query(Employee)
            .filter(Employee.status == "TERMINATED", Employee.termination_reason != "PerformanceSeparation")
            .first()
        )
        # A promotion recorded AFTER the exit must not leak into the leaver's features.
        late_day = date.today()
        db.add(
            JobHistory(
                employee_id=leaver.id,
                department_id=leaver.department_id,
                position_id=leaver.position_id,
                base_salary=leaver.base_salary * 2,
                change_type="PROMOTION",
                effective_date=late_day,
                notes="test: after exit",
            )
        )
        db.commit()
        term, hire, promo = leaver.termination_date, leaver.hire_date, leaver.last_promotion_date
        expected_pay = leaver.base_salary / ((leaver.position.min_salary + leaver.position.max_salary) / 2)
        try:
            data = svc._load(db, date.today())
            row = next(r for r in svc.build_training_set(data).rows if r.employee_id == leaver.id)
        finally:
            db.query(JobHistory).filter(JobHistory.notes == "test: after exit").delete()
            db.commit()

    assert row.label == 1
    assert row.features.as_of == term
    assert row.features.tenure_years == pytest.approx((term - hire).days / 365.25)
    # The promotion after the exit is ignored...
    since = promo if promo and promo <= term else hire
    assert row.features.years_since_promotion == pytest.approx((term - since).days / 365.25)
    # ...and so is its doubled salary: pay is the salary held on the leaving date.
    assert row.features.pay_vs_role == pytest.approx(expected_pay)


def test_stayer_features_are_calculated_today():
    with SessionLocal() as db:
        data = svc._load(db, date.today())
        stayers = [r for r in svc.build_training_set(data).rows if r.label == 0]
    assert stayers and all(r.features.as_of == date.today() for r in stayers)


# --- Model and scores ----------------------------------------------------------


def test_scores_are_between_0_and_1_and_sorted():
    res = client.get("/api/v1/analytics/attrition", headers=_headers(ADMIN))
    assert res.status_code == 200, res.text
    body = res.json()
    scores = [e["score"] for e in body["employees"]]
    assert scores and all(0.0 <= s <= 1.0 for s in scores)
    assert scores == sorted(scores, reverse=True)
    counts = body["counts"]
    assert counts["high"] + counts["medium"] + counts["low"] == len(scores)
    for e in body["employees"]:
        expected = "HIGH" if e["score"] > 0.6 else "MEDIUM" if e["score"] >= 0.3 else "LOW"
        assert e["level"] == expected
        if e["level"] != "LOW":
            assert all(r["action"] for r in e["reasons"])
    model = body["model"]
    assert model["n_excluded"] > 0
    assert model["n_leavers"] + model["n_stayers"] == model["n_samples"]
    assert model["roc_auc"] is not None and 0.0 <= model["roc_auc"] <= 1.0
    assert body["disclaimer"] == "Predictions support HR decisions. They do not replace them."


def test_low_pay_short_tenure_scores_higher_than_a_typical_employee():
    with SessionLocal() as db:
        run = svc.train_model(db)
        scorer = svc._Scorer.build(db, run)
        current = scorer.current()
        _person, typical = current[0]
        avg = scorer.encoder.impute
        typical = replace(
            typical,
            tenure_years=avg["tenure_years"],
            pay_vs_role=avg["pay_vs_role"],
            performance=avg["performance"],
        )
        at_risk = replace(typical, tenure_years=0.4, pay_vs_role=0.85)
    assert scorer.score(at_risk) > scorer.score(typical)
    assert {r.key for r in scorer.reasons(at_risk)} >= {"pay_vs_role", "tenure_years"}


def test_high_overtime_and_no_promotion_raise_warning_signals():
    with SessionLocal() as db:
        scorer = svc._Scorer.build(db, svc.latest_model(db))
        flagged = {s.key for p, f in scorer.current() for s in scorer.signals(p, f)}
    # Seed gives every 9th employee heavy overtime and many no promotion for 3+ years.
    assert "overtime" in flagged
    assert "no_promotion" in flagged


def test_retrain_saves_a_new_model_run():
    headers = _headers(ADMIN)
    first = client.post("/api/v1/analytics/attrition/retrain", headers=headers).json()
    second = client.post("/api/v1/analytics/attrition/retrain", headers=headers).json()
    assert second["id"] > first["id"]
    assert second["trained_by"] == ADMIN
    assert second["roc_auc"] == first["roc_auc"]  # deterministic


# --- Access and privacy ----------------------------------------------------------


def test_employee_cannot_open_attrition_pages():
    headers = _headers(EMPLOYEE)
    for path in ("/attrition", "/attrition/my-department", "/attrition/employees/5"):
        assert client.get(f"/api/v1/analytics{path}", headers=headers).status_code == 403
    assert client.post("/api/v1/analytics/attrition/retrain", headers=headers).status_code == 403


def test_manager_sees_department_totals_only():
    headers = _headers(MANAGER)
    assert client.get("/api/v1/analytics/attrition", headers=headers).status_code == 403
    assert client.get("/api/v1/analytics/attrition/employees/5", headers=headers).status_code == 403
    res = client.get("/api/v1/analytics/attrition/my-department", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    dept = body["department"]
    assert dept["code"] == "ENG"
    assert dept["counts"]["high"] + dept["counts"]["medium"] + dept["counts"]["low"] == dept["headcount"]
    text = res.text
    with SessionLocal() as db:
        names = [f"{e.first_name} {e.last_name}" for e in db.query(Employee).all()]
    assert not any(n in text for n in names)
    assert "score" not in text


def test_detail_shows_reasons_actions_and_features():
    headers = _headers(ADMIN)
    top = client.get("/api/v1/analytics/attrition", headers=headers).json()["employees"][0]
    res = client.get(f"/api/v1/analytics/attrition/employees/{top['employee_id']}", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["employee"]["score"] == top["score"]
    assert body["employee"]["reasons"]
    assert len(body["features"]) == 4
    assert client.get("/api/v1/analytics/attrition/employees/999999", headers=headers).status_code == 404
