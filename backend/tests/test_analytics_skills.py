"""Module 3 feature 3.2.4 — skills intelligence: matching, cleanup, gaps, experts, access."""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_analytics_skills.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from datetime import date  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.analytics import skills_service as svc  # noqa: E402
from app.modules.auth.models import User  # noqa: E402
from app.modules.core_hr.models import Employee  # noqa: E402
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
URL = "/api/v1/analytics/skills"


def _login(email: str) -> tuple[dict[str, str], dict]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


# --- Match score -----------------------------------------------------------------


def test_all_required_skills_is_100_and_none_is_0():
    required = {"Python": 3, "SQL & Data Modeling": 3}
    assert svc.match_score(required, {}, {"Python": 3, "SQL & Data Modeling": 5}).score == 100.0
    none = svc.match_score(required, {}, {"Negotiation": 5})
    assert none.score == 0.0
    assert {m.skill for m in none.missing} == set(required)


def test_required_skills_count_more_than_nice_to_have():
    required, nice = {"Python": 3}, {"Cloud & DevOps": 3}
    only_required = svc.match_score(required, nice, {"Python": 3}).score
    only_nice = svc.match_score(required, nice, {"Cloud & DevOps": 3}).score
    assert only_required > only_nice
    assert only_required == pytest.approx(100 * 2 / 3, abs=0.1)


def test_lower_level_gives_partial_points_and_is_listed_as_missing():
    m = svc.match_score({"Python": 4}, {}, {"Python": 2})
    assert m.score == 50.0
    assert m.missing[0].have_level == 2 and m.missing[0].need_level == 4


# --- Name cleanup ------------------------------------------------------------------


@pytest.mark.parametrize("raw", ["Python", "python", " PYTHON ", "Python 3", "python3.11", "py"])
def test_python_spellings_are_one_skill(raw):
    assert svc.canonical_skill(raw) == "Python"


def test_aliases_and_unknown_skills():
    assert svc.canonical_skill("k8s") == "Cloud & DevOps"
    assert svc.canonical_skill("SQL") == "SQL & Data Modeling"
    assert svc.canonical_skill("people management") == "People Leadership"
    assert svc.canonical_skill("rust") == "Rust"  # unknown skills keep their own (tidied) name


# --- Gaps and experts ------------------------------------------------------------------


def test_gap_known_example():
    rows = svc.skill_gaps({"Python": 10, "SQL": 4, "Excel": 0}, {"Python": 6, "SQL": 5, "Excel": 3})
    assert rows[0] == ("Python", 10, 6, 4)
    assert [r[0] for r in rows] == ["Python", "SQL", "Excel"]
    assert rows[1][3] == -1 and rows[2][3] == -3


def test_single_expert_detection():
    holders = {"Rust": [7], "Python": [1, 2], "SQL": [3, 4, 5]}
    assert svc.single_expert_skills(holders) == {"Rust": 7}


def _give_unique_skill() -> int:
    """Give one current employee a skill nobody else has; return the employee id."""
    with SessionLocal() as db:
        emp = db.query(Employee).filter(Employee.status == "ACTIVE", Employee.id > 10).first()
        skill = Skill(name="Rust", category="Technical")
        db.add(skill)
        db.flush()
        db.add(EmployeeSkill(employee_id=emp.id, skill_id=skill.id, proficiency_level=5, last_assessed_date=date.today()))
        db.commit()
        return emp.id


@pytest.mark.parametrize("risk, critical", [("HIGH", True), ("MEDIUM", False), ("LOW", False)])
def test_critical_warning_only_when_single_expert_is_high_risk(monkeypatch, risk, critical):
    with SessionLocal() as db:
        existing = db.query(Skill).filter(Skill.name == "Rust").first()
        emp_id = (
            db.query(EmployeeSkill).filter(EmployeeSkill.skill_id == existing.id).first().employee_id
            if existing
            else None
        )
    emp_id = emp_id or _give_unique_skill()
    monkeypatch.setattr(svc, "_risk_levels", lambda db: {emp_id: risk})
    with SessionLocal() as db:
        admin = db.query(User).filter(User.role == "HR_ADMIN").first()
        out = svc.overview(db, admin)
    rust = next(s for s in out.single_experts if s.skill == "Rust")
    assert rust.holder.employee_id == emp_id
    assert rust.risk_level == risk
    assert rust.critical is critical
    singles_critical = sum(1 for s in out.single_experts if s.critical)
    assert singles_critical == (1 if critical else 0)


# --- API and access --------------------------------------------------------------------------


def test_hr_overview_has_gaps_heatmap_and_roles():
    headers, _ = _login(ADMIN)
    res = client.get(URL, headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    gaps = [g["gap"] for g in body["gaps"]]
    assert gaps == sorted(gaps, reverse=True)
    assert all(g["gap"] == g["demand"] - g["supply"] for g in body["gaps"])
    assert len(body["heatmap"]) == 6
    assert all(0 <= c["share"] <= 1 for row in body["heatmap"] for c in row["cells"])
    assert body["roles"] and body["is_hr"] is True


def test_role_matcher_ranks_internal_people_without_step_downs():
    headers, _ = _login(ADMIN)
    roles = client.get(URL, headers=headers).json()["roles"]
    senior = next(r for r in roles if r["title"] == "Senior Software Engineer")
    res = client.get(f"{URL}/roles/{senior['position_id']}", headers=headers)
    body = res.json()
    scores = [m["match"]["score"] for m in body["matches"]]
    assert scores == sorted(scores, reverse=True) and len(scores) <= 5
    positions = {m["person"]["position"] for m in body["matches"]}
    assert "Senior Software Engineer" not in positions  # already in the role
    assert not positions & {"Engineering Manager", "VP of Engineering"}  # no step down


def test_employee_sees_only_own_skills():
    headers, user = _login(EMPLOYEE)
    me = client.get(f"{URL}/me", headers=headers)
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["person"]["employee_id"] == user["employee_id"]
    assert body["similar"] == []  # never other people
    assert client.get(URL, headers=headers).status_code == 403
    assert client.get(f"{URL}/roles/1", headers=headers).status_code == 403
    other = 5 if user["employee_id"] != 5 else 6
    assert client.get(f"{URL}/people/{other}", headers=headers).status_code == 403


def test_manager_sees_only_own_team():
    headers, _ = _login(MANAGER)
    body = client.get(URL, headers=headers).json()
    assert body["scope"]["code"] == "ENG" and body["is_hr"] is False
    assert {p["department"] for p in body["people"]} == {"Engineering"}
    assert [h["department"] for h in body["heatmap"]] == ["Engineering"]
    assert body["expertise_risk"] == []  # attrition risk stays HR-only
    assert all(s["risk_level"] is None for s in body["single_experts"])
    with SessionLocal() as db:
        outsider = (
            db.query(Employee)
            .filter(Employee.status == "ACTIVE", Employee.department_id != body["scope"]["id"])
            .first()
            .id
        )
    assert client.get(f"{URL}/people/{outsider}", headers=headers).status_code == 403
    for row in client.get(f"{URL}/roles/{body['roles'][0]['position_id']}", headers=headers).json()["matches"]:
        assert row["person"]["department"] == "Engineering"
