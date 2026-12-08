import json
import os
from datetime import date
from pathlib import Path
from tempfile import gettempdir

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(gettempdir()) / 'hrm_test_phase0.db'}")

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation import ollama_client  # noqa: E402
from app.modules.core_hr.models import Employee  # noqa: E402
from app.modules.talent.models import EmployeeSkill, PositionSkill, Skill, TrainingCourse  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


BASE = "/api/v1/ai/training-recommendations"
DOMAIN = "@enterprise-hrm.local"


@pytest.fixture
def client():
    seed_database(reset=True)
    return TestClient(app)


def _login(client, username):
    response = client.post(
        "/api/v1/auth/login", json={"email": username + DOMAIN, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _assess_alex(**gaps):
    with SessionLocal.begin() as db:
        employee = db.scalar(select(Employee).where(Employee.email == "alex.rivera" + DOMAIN))
        requirements = db.execute(
            select(PositionSkill.skill_id, Skill.name, PositionSkill.required_level)
            .join(Skill, Skill.id == PositionSkill.skill_id)
            .where(PositionSkill.position_id == employee.position_id)
        ).all()
        for skill_id, name, required in requirements:
            db.add(EmployeeSkill(
                employee_id=employee.id,
                skill_id=skill_id,
                proficiency_level=gaps.get(name, required),
                last_assessed_date=date(2100, 1, 1),
            ))
        return employee.id


def _no_ollama(*args, **kwargs):
    pytest.fail("This scenario must not call Ollama.")


def test_training_matches_latest_levels_and_persists_hr_decisions(client, monkeypatch):
    admin_headers, admin = _login(client, "marcus.vance")
    employee_id = _assess_alex(**{"Python": 1, "TypeScript & React": 2})
    employee_url = f"{BASE}/employees/{employee_id}"
    assert client.get(employee_url, headers=admin_headers).json() == []

    def explain(messages, *, json_output):
        assert json_output
        facts = json.loads(messages[1]["content"])
        by_course = {value["course_title"]: value["skill_gaps"] for value in facts.values()}
        assert by_course == {
            "Applied Python Foundations": [{"skill": "Python", "current_level": 1, "required_level": 3}],
            "TypeScript and React Workshop": [{"skill": "TypeScript & React", "current_level": 2, "required_level": 3}],
        }
        assert "Alex" not in messages[1]["content"] and "employee_id" not in messages[1]["content"]
        return json.dumps({
            key: (
                f"Recommended because it covers {gap['skill']} "
                f"(assessed {gap['current_level']}/5, required {gap['required_level']}/5)."
            )
            for key, value in facts.items()
            for gap in value["skill_gaps"][:1]
        })

    monkeypatch.setattr(ollama_client, "generate_reply", explain)
    response = client.post(f"{employee_url}/generate", headers=admin_headers)
    assert response.status_code == 200, response.text
    recommendations = response.json()["recommendations"]
    assert len(recommendations) == 2
    assert all(item["status"] == "PENDING" for item in recommendations)

    for item, decision in zip(recommendations, ("ACCEPTED", "REJECTED"), strict=True):
        review_url = f"{BASE}/{item['id']}/decide"
        response = client.post(review_url, headers=admin_headers, json={"decision": decision})
        assert response.status_code == 200
        assert response.json()["status"] == decision
        assert response.json()["reviewed_by_user_id"] == admin["id"]
        assert response.json()["reviewed_at"] is not None
        assert client.post(review_url, headers=admin_headers, json={"decision": decision}).status_code == 409

    monkeypatch.setattr(ollama_client, "generate_reply", _no_ollama)
    repeated = client.post(f"{employee_url}/generate", headers=admin_headers)
    assert repeated.status_code == 200
    assert [item["status"] for item in repeated.json()["recommendations"]] == ["ACCEPTED", "REJECTED"]
    assert client.get(employee_url, headers=admin_headers).json() == repeated.json()["recommendations"]


@pytest.mark.parametrize("with_gap", [False, True])
def test_no_match_skips_ollama(client, monkeypatch, with_gap):
    headers, _ = _login(client, "marcus.vance")
    employee_id = _assess_alex(**({"Python": 1} if with_gap else {}))
    if with_gap:
        with SessionLocal.begin() as db:
            db.execute(update(TrainingCourse).where(TrainingCourse.code == "PY-FOUND").values(is_active=False))
    monkeypatch.setattr(ollama_client, "generate_reply", _no_ollama)
    response = client.post(f"{BASE}/employees/{employee_id}/generate", headers=headers)
    assert response.status_code == 200
    result = response.json()
    assert result["recommendations"] == []
    assert ("No active catalog courses match" if with_gap else "No assessed skill gaps") in result["message"]


@pytest.mark.parametrize("username", ["alex.rivera", "sarah.chen"])
def test_non_hr_cannot_list_generate_or_review(client, monkeypatch, username):
    headers, user = _login(client, username)
    monkeypatch.setattr(ollama_client, "generate_reply", _no_ollama)
    employee_url = f"{BASE}/employees/{user['employee_id']}"
    assert client.get(employee_url, headers=headers).status_code == 403
    assert client.post(f"{employee_url}/generate", headers=headers).status_code == 403
    assert client.post(f"{BASE}/1/decide", headers=headers, json={"decision": "ACCEPTED"}).status_code == 403


@pytest.mark.parametrize("invalid_key", [True, False])
def test_invalid_model_output_creates_no_recommendations(client, monkeypatch, invalid_key):
    headers, _ = _login(client, "marcus.vance")
    employee_id = _assess_alex(Python=1)
    employee_url = f"{BASE}/employees/{employee_id}"
    def invent_completion(messages, **kwargs):
        facts = json.loads(messages[1]["content"])
        return json.dumps({"999" if invalid_key else next(iter(facts)): "The employee completed the course."})

    monkeypatch.setattr(ollama_client, "generate_reply", invent_completion)
    assert client.post(f"{employee_url}/generate", headers=headers).status_code == 503
    assert client.get(employee_url, headers=headers).json() == []


def test_seeded_ryan_garcia_emp_0013_matches_expected_demo_courses(client, monkeypatch):
    headers, _ = _login(client, "marcus.vance")
    with SessionLocal() as db:
        ryan = db.scalar(select(Employee).where(Employee.employee_code == "EMP-0013"))
        assert ryan is not None
        assert f"{ryan.first_name} {ryan.last_name}" == "Ryan Garcia"
        ryan_id = ryan.id

    def explain(messages, *, json_output):
        assert json_output
        facts = json.loads(messages[1]["content"])
        by_course = {value["course_title"]: value["skill_gaps"] for value in facts.values()}
        assert by_course["Applied Python Foundations"] == [
            {"skill": "Python", "current_level": 2, "required_level": 4}
        ]
        assert by_course["TypeScript and React Workshop"] == [
            {"skill": "TypeScript & React", "current_level": 2, "required_level": 4}
        ]
        return json.dumps({
            key: (
                f"Recommended because it covers {gap['skill']} "
                f"(assessed {gap['current_level']}/5, required {gap['required_level']}/5)."
            )
            for key, value in facts.items()
            for gap in value["skill_gaps"][:1]
        })

    monkeypatch.setattr(ollama_client, "generate_reply", explain)
    res = client.post(f"{BASE}/employees/{ryan_id}/generate", headers=headers)
    assert res.status_code == 200, res.text
    titles = {item["course_title"] for item in res.json()["recommendations"]}
    assert {"Applied Python Foundations", "TypeScript and React Workshop"} <= titles

