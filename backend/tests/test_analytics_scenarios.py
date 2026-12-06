"""Module 3 feature 3.2.5 — scenario analysis: engine, links to 3.2.3/3.2.4, safety, access."""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_analytics_scenarios.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from datetime import date  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.analytics import scenario_service as sc  # noqa: E402
from app.modules.analytics import workforce_service as wf  # noqa: E402
from app.modules.analytics.schemas import (  # noqa: E402
    CutChange,
    RaiseChange,
    RecruitmentChange,
    ScenarioParams,
)
from app.modules.auth.models import User  # noqa: E402
from app.modules.core_hr.models import Department, Employee, EmploymentContract, JobHistory, PayrollRecord  # noqa: E402
from app.modules.talent.models import EmployeeSkill, Skill  # noqa: E402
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
URL = "/api/v1/analytics/scenarios"


def _headers(email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _dept_id(code: str) -> int:
    with SessionLocal() as db:
        return db.scalars(select(Department.id).where(Department.code == code)).one()


def _run(params: ScenarioParams):
    with SessionLocal() as db:
        return sc.run(db, params)


# --- Engine -------------------------------------------------------------------------


def test_empty_scenario_equals_baseline_and_the_forecast():
    r = _run(ScenarioParams())
    assert r.scenario == r.baseline
    assert r.cost_delta == 0 and r.exits_avoided == 0
    with SessionLocal() as db:
        admin = db.query(User).filter(User.role == "HR_ADMIN").first()
        plan = wf.build_plan(db, admin, months=12)
    assert [p.headcount for p in r.baseline.series] == [f.headcount for f in plan.forecast]


def test_hiring_freeze_never_increases_headcount():
    r = _run(ScenarioParams(months=12, recruitment=[RecruitmentChange(freeze_months=12)]))
    path = [p.headcount for p in r.scenario.series]
    start = r.scenario.departments and sum(d.start_headcount for d in r.scenario.departments)
    assert all(b <= a + 1e-9 for a, b in zip([start, *path], path))
    assert r.scenario.end_headcount < r.baseline.end_headcount


def test_general_raise_adds_exactly_that_percent_to_salaries_and_keeps_risk():
    r = _run(ScenarioParams(raises=[RaiseChange(pct=10)]))
    assert r.scenario.salary_cost == pytest.approx(r.baseline.salary_cost * 1.10, rel=1e-6)
    assert r.scenario.benefits_cost == pytest.approx(r.baseline.benefits_cost, rel=1e-6)
    assert r.scenario.high_risk == r.baseline.high_risk
    assert r.risk_lower == 0 and r.risk_higher == 0
    assert r.scenario.end_headcount == r.baseline.end_headcount


def test_targeted_raise_for_underpaid_lowers_their_risk():
    r = _run(ScenarioParams(raises=[RaiseChange(pct=8, target="underpaid")]))
    assert r.risk_lower > 0 and r.risk_higher == 0
    assert r.scenario.high_risk < r.baseline.high_risk
    assert r.scenario.expected_exits < r.baseline.expected_exits
    assert r.exits_avoided > 0 and r.money_from_exits > 0


def test_above_market_general_raise_also_lowers_risk():
    r = _run(ScenarioParams(raises=[RaiseChange(pct=10, above_market=True)]))
    assert r.risk_lower > 0


def test_cutting_the_only_expert_raises_a_critical_warning():
    with SessionLocal() as db:
        fin = db.scalars(select(Department).where(Department.code == "FIN")).one()
        expert = db.query(Employee).filter(Employee.department_id == fin.id, Employee.status == "ACTIVE").first()
        skill = Skill(name="Kubernetes Operators", category="Technical")
        db.add(skill)
        db.flush()
        db.add(EmployeeSkill(employee_id=expert.id, skill_id=skill.id, proficiency_level=5, last_assessed_date=date.today()))
        db.commit()
        fin_size = db.query(Employee).filter(Employee.department_id == fin.id, Employee.status == "ACTIVE").count()
        fin_id = fin.id
    r = _run(ScenarioParams(cuts=[CutChange(department_id=fin_id, count=fin_size)]))
    kube = next(s for s in r.skills if s.skill == "Kubernetes Operators")
    assert kube.lost_entirely and kube.last_expert_lost
    assert any(w.level == "critical" and "Kubernetes Operators" in w.text for w in r.warnings)
    # Nothing is lost when nobody is cut.
    assert _run(ScenarioParams()).skills == []


def test_running_and_saving_never_change_real_data():
    def snapshot():
        with SessionLocal() as db:
            return (
                [(e.id, e.department_id, e.status, e.base_salary) for e in db.query(Employee).order_by(Employee.id)],
                db.scalar(select(func.count(PayrollRecord.id))),
                db.scalar(select(func.sum(PayrollRecord.gross_pay))),
                db.scalar(select(func.count(JobHistory.id))),
                db.scalar(select(func.sum(EmploymentContract.annual_salary))),
            )

    before = snapshot()
    headers = _headers(ADMIN)
    heavy = {
        "months": 12,
        "cuts": [{"department_id": _dept_id("OPS"), "count": 5}],
        "merges": [{"from_department_id": _dept_id("PRD"), "into_department_id": _dept_id("ENG")}],
        "raises": [{"pct": 15, "target": "all"}],
        "recruitment": [{"freeze_months": 6}],
    }
    assert client.post(f"{URL}/run", json=heavy, headers=headers).status_code == 200
    saved = client.post(URL, json={"name": "Safety check", "params": heavy}, headers=headers)
    assert saved.status_code == 201
    assert snapshot() == before


# --- Validation -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params, message",
    [
        ({"recruitment": [{"hires_per_month": -1}]}, "negative"),
        ({"recruitment": [{"extra_hires": -3}]}, "negative"),
        ({"cuts": [{"department_id": 1, "count": 10_000}]}, "Cannot cut"),
        ({"raises": [{"pct": -150}]}, "-100%"),
        ({"months": 9}, "6 or 12"),
        ({"merges": [{"from_department_id": 1, "into_department_id": 1}]}, "itself"),
        ({"moves": [{"from_department_id": 1, "to_department_id": 2, "count": 10_000}]}, "Cannot move"),
    ],
)
def test_invalid_inputs_are_rejected_with_clear_messages(params, message):
    res = client.post(f"{URL}/run", json=params, headers=_headers(ADMIN))
    assert res.status_code == 400
    assert message in res.json()["detail"]


def test_empty_name_is_rejected():
    res = client.post(URL, json={"name": "   ", "params": {}}, headers=_headers(ADMIN))
    assert res.status_code == 400 and "name" in res.json()["detail"]


# --- Save, load, duplicate, compare ----------------------------------------------------------


def test_save_load_duplicate_compare_delete():
    headers = _headers(ADMIN)
    params = {
        "months": 6,
        "raises": [{"department_id": _dept_id("ENG"), "pct": 5, "target": "underpaid", "above_market": False}],
        "recruitment": [{"department_id": None, "freeze_months": 3, "hires_per_month": None, "extra_hires": 0, "extra_hires_months": 3}],
    }
    created = client.post(URL, json={"name": "Freeze + ENG raise", "description": "test", "params": params}, headers=headers)
    assert created.status_code == 201, created.text
    sid = created.json()["id"]
    assert created.json()["created_by"] == ADMIN

    loaded = client.get(f"{URL}/{sid}", headers=headers).json()
    expected = ScenarioParams.model_validate(params).model_dump()
    assert loaded["params"] == expected
    assert loaded["headline"]["months"] == 6

    copy = client.post(f"{URL}/{sid}/duplicate", headers=headers).json()
    assert copy["name"] == "Freeze + ENG raise (copy)" and copy["params"] == expected

    cmp = client.post(f"{URL}/compare", json={"ids": [sid, copy["id"]]}, headers=headers)
    assert cmp.status_code == 200
    body = cmp.json()
    assert [s["id"] for s in body["scenarios"]] == [sid, copy["id"]]
    assert body["scenarios"][0]["result"]["scenario"] == body["scenarios"][1]["result"]["scenario"]

    assert client.delete(f"{URL}/{copy['id']}", headers=headers).status_code == 204
    assert client.get(f"{URL}/{copy['id']}", headers=headers).status_code == 404


def test_seeded_legacy_scenario_still_loads():
    items = client.get(URL, headers=_headers(ADMIN)).json()
    legacy = next(s for s in items if s["converted_from_legacy"])
    assert legacy["params"]["raises"][0]["pct"] == 4.0


def test_break_even_finder():
    res = client.post(f"{URL}/break-even", json={"department_id": _dept_id("ENG")}, headers=_headers(ADMIN))
    assert res.status_code == 200
    body = res.json()
    highs = [s["high_risk"] for s in body["steps"]]
    assert highs == sorted(highs, reverse=True)
    if body["smallest_pct"] is not None:
        assert highs[-1] == 0


# --- Access ---------------------------------------------------------------------------------


@pytest.mark.parametrize("email", [EMPLOYEE, MANAGER])
def test_only_hr_can_use_scenarios(email):
    headers = _headers(email)
    assert client.get(URL, headers=headers).status_code == 403
    assert client.post(f"{URL}/run", json={}, headers=headers).status_code == 403
    assert client.post(URL, json={"name": "x", "params": {}}, headers=headers).status_code == 403
