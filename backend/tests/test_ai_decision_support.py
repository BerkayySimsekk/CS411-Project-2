import json
import os
from pathlib import Path
from tempfile import gettempdir

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(gettempdir()) / 'hrm_test_phase0.db'}")

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation import ollama_client  # noqa: E402
from app.modules.ai_automation.models import DecisionRecommendation, PolicyDocument  # noqa: E402
from app.modules.analytics.models import SavedScenario  # noqa: E402
from app.modules.core_hr.models import Employee  # noqa: E402
from app.modules.talent.models import Candidate, EmployeeSkill  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402

COPILOT = "/api/v1/ai/copilot/chat"
DECISIONS = "/api/v1/ai/decision-support"
SCENARIOS = "/api/v1/analytics/scenarios"
INCOMPLETE_ALLOCATION_NAME = "Demo · Incomplete allocation (missing capacity data)"


@pytest.fixture(scope="module")
def client():
    seed_database(reset=True)
    return TestClient(app)


def _login(client, username):
    response = client.post("/api/v1/auth/login", json={
        "email": f"{username}@enterprise-hrm.local", "password": DEMO_PASSWORD,
    })
    assert response.status_code == 200
    body = response.json()
    return {"Authorization": "Bearer " + body["access_token"]}, body["user"]


@pytest.mark.parametrize("account", ["alex.rivera", "sarah.chen", "marcus.vance"])
def test_bilingual_benefits_and_personal_scope(client, monkeypatch, account):
    headers, user = _login(client, account)

    def benefits_answer(messages):
        prompt = messages[1]["content"]
        assert "benefits-and-learning-stipend" in prompt
        assert "payroll-and-compensation-guide" not in prompt
        assert "$1,500" in prompt
        return "Health coverage and a learning stipend are provided."

    monkeypatch.setattr(ollama_client, "generate_reply", benefits_answer)
    for question in ("What employee benefits are available?", "Şirketin sunduğu yan haklar nelerdir?"):
        result = client.post(COPILOT, headers=headers, json={"question": question})
        assert result.status_code == 200
        assert [source["slug"] for source in result.json()["sources"]] == ["benefits-and-learning-stipend"]

    def no_model(*args, **kwargs):
        pytest.fail("Private data or unavailable evidence must not be sent to Ollama.")

    monkeypatch.setattr(ollama_client, "generate_reply", no_model)
    emp = user["employee_id"]
    core = client.get(f"/api/v1/core-hr/leaves/balance/{emp}", headers=headers).json()
    leave = client.post(COPILOT, headers=headers, json={"question": "How many vacation days do I have left?"}).json()
    assert f"{core['annual_leave_balance']:g} days" in leave["answer"]
    payroll = client.get(f"/api/v1/core-hr/payroll/records?employee_id={emp}&limit=1", headers=headers).json()[0]
    pay = client.post(COPILOT, headers=headers, json={"question": "Show my latest payslip"}).json()
    assert f"{payroll['gross_pay']:,.2f} USD" in pay["answer"]
    assert f"{payroll['net_pay']:,.2f} USD" in pay["answer"]
    assert payroll["pay_period"] in pay["answer"]
    for question in ("Show the latest payslip for employee ID 1.", "How many vacation days does employee ID 1 have left?"):
        result = client.post(COPILOT, headers=headers, json={"question": question})
        assert result.status_code == 200
        assert "only" in result.json()["answer"]


def test_benefits_auth_and_missing_policy(client, monkeypatch):
    question = {"question": "Employee benefits nelerdir?"}
    assert client.post(COPILOT, json=question).status_code == 401
    headers, _ = _login(client, "marcus.vance")

    def unexpected(*args, **kwargs):
        pytest.fail("Ollama must not be used without a benefits policy.")

    monkeypatch.setattr(ollama_client, "generate_reply", unexpected)
    with SessionLocal.begin() as db:
        policy = db.scalar(select(PolicyDocument).where(PolicyDocument.slug == "benefits-and-learning-stipend"))
        policy.slug = "temporarily-unavailable-test-benefits"
    try:
        result = client.post(COPILOT, headers=headers, json=question)
        assert result.status_code == 200 and result.json()["sources"] == []
    finally:
        with SessionLocal.begin() as db:
            policy = db.scalar(select(PolicyDocument).where(PolicyDocument.slug == "temporarily-unavailable-test-benefits"))
            policy.slug = "benefits-and-learning-stipend"


@pytest.mark.parametrize("kind", ["recruitment", "talent", "workforce"])
def test_decision_checks_evidence_authorization_and_hr_review(client, monkeypatch, kind):
    hr, reviewer = _login(client, "marcus.vance")
    manager, _ = _login(client, "sarah.chen")
    employee, alex = _login(client, "alex.rivera")
    with SessionLocal() as db:
        if kind == "recruitment":
            subject_id = db.scalar(select(Candidate.id).where(Candidate.email == "candidate.0.0@talent-pool.example"))
        elif kind == "talent":
            subject_id = alex["employee_id"]
        else:
            subject_id = db.scalar(select(SavedScenario.id).where(SavedScenario.name.like("Demo%allocation")))
    url = f"{DECISIONS}/{kind}/{subject_id}"

    calls = []
    def explain(messages):
        payload = json.loads(messages[-1]["content"])
        assert payload["review_type"] == kind
        assert "Alex Rivera" not in messages[-1]["content"]
        calls.append(payload)
        return "HR should review the recorded evidence and any missing information."

    monkeypatch.setattr(ollama_client, "generate_reply", explain)
    for headers in (manager, employee):
        assert client.get(f"{DECISIONS}/{kind}/subjects", headers=headers).status_code == 403
        assert client.get(url, headers=headers).status_code == 403
        assert client.post(f"{url}/evaluate", headers=headers).status_code == 403

    response = client.post(f"{url}/evaluate", headers=hr)
    assert response.status_code == 200, response.text
    payload = response.json()
    if kind == "recruitment":
        assert {item["status"] for item in payload["findings"]} == {"MET", "GAP", "UNKNOWN"}
        assert any(item["criterion"] == "Relevant experience (years)" and item["status"] == "MET" for item in payload["findings"])
    elif kind == "talent":
        assert any("Python" in finding["criterion"] and finding["status"] == "MET" for finding in payload["findings"])
    else:
        assert "EMP-0004" in payload["recommendation"]["title"]
        assert any("headroom 10 h" in finding["evidence"] for finding in payload["findings"])
        match, = [finding["allocation_match"] for finding in payload["findings"] if finding["allocation_match"]]
        assert match == {
            "employee_code": "EMP-0004", "skill": "Python", "assessed_level": 4, "required_level": 3,
            "roster_size": 1, "task_hours": 6, "contracted_hours": 40,
            "committed_hours": 30, "remaining_hours": 10,
        }
        rationale = payload["recommendation"]["rationale"]
        for text in ("6-hour task", "assessed 4/5, required 3/5", "1 person", "10 hours remaining"):
            assert text in rationale
    recommendation = payload["recommendation"]
    assert recommendation["status"] == "PENDING"
    assert client.post(f"{url}/evaluate", headers=hr).json()["recommendation"]["id"] == recommendation["id"]
    assert len(calls) == (0 if kind == "workforce" else 1)
    decision_url = f"{DECISIONS}/recommendations/{recommendation['id']}/decide"
    assert client.post(decision_url, headers=manager, json={"decision": "ACCEPTED"}).status_code == 403
    decision = "REJECTED" if kind == "talent" else "ACCEPTED"
    reviewed = client.post(decision_url, headers=hr, json={"decision": decision})
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == decision
    assert reviewed.json()["reviewed_by_user_id"] == reviewer["id"]
    assert reviewed.json()["reviewed_at"]
    assert client.post(decision_url, headers=hr, json={"decision": decision}).status_code == 409
    if kind == "workforce":
        with SessionLocal.begin() as db:
            record = db.get(DecisionRecommendation, recommendation["id"])
            record.findings = [
                {key: value for key, value in finding.items() if key != "allocation_match"}
                for finding in record.findings
            ]
            record.rationale = "Four workers are available."
        historical, = client.get(url, headers=hr).json()
        assert historical["id"] == recommendation["id"]
        assert "Four workers" not in historical["rationale"]
        rerun = client.post(f"{url}/evaluate", headers=hr).json()["recommendation"]
        assert rerun == client.get(url, headers=hr).json()[0] == reviewed.json()
        assert calls == []


def test_scenario_types_are_isolated(client):
    headers, _ = _login(client, "marcus.vance")
    with SessionLocal.begin() as db:
        legacy_analytics_id = db.scalar(select(SavedScenario.id).where(SavedScenario.name.like("FY2027%")))
        legacy_allocation_id = db.execute(
            select(SavedScenario.id).where(SavedScenario.name == "Demo · Engineering weekly allocation")
        ).scalar_one()
        incomplete_allocation_id = db.execute(
            select(SavedScenario.id).where(SavedScenario.name == INCOMPLETE_ALLOCATION_NAME)
        ).scalar_one()
        new_allocation = SavedScenario(name="New allocation", parameters_json={"allocation": {}})
        db.add(new_allocation)
        db.flush()
        new_allocation_id = new_allocation.id
    created = client.post(SCENARIOS, headers=headers, json={"name": "New what-if", "params": {"months": 12}})
    assert created.status_code == 201
    new_analytics_id = created.json()["id"]

    assert {item["id"] for item in client.get(SCENARIOS, headers=headers).json()} == {
        legacy_analytics_id, new_analytics_id,
    }
    allocation_ids = {legacy_allocation_id, incomplete_allocation_id, new_allocation_id}
    assert {item["id"] for item in client.get(f"{DECISIONS}/workforce/subjects", headers=headers).json()} == allocation_ids
    for ident in (legacy_analytics_id, new_analytics_id):
        path = f"{DECISIONS}/workforce/{ident}"
        assert client.get(path, headers=headers).status_code == 404
        assert client.post(f"{path}/evaluate", headers=headers).status_code == 404
    for ident in allocation_ids:
        path = f"{SCENARIOS}/{ident}"
        assert client.get(path, headers=headers).status_code == 404
        assert client.put(path, headers=headers, json={"name": "Wrong type", "params": {"months": 12}}).status_code == 404
        assert client.delete(path, headers=headers).status_code == 404

    incomplete = client.post(f"{DECISIONS}/workforce/{incomplete_allocation_id}/evaluate", headers=headers)
    assert incomplete.status_code == 200, incomplete.text
    assert incomplete.json()["recommendation"] is None
    assert any(
        item["criterion"] == "committed_hours" and item["status"] == "UNKNOWN"
        for item in incomplete.json()["findings"]
    )


def test_missing_allocation_data_does_not_call_model_or_save(client, monkeypatch):
    headers, _ = _login(client, "marcus.vance")
    with SessionLocal.begin() as db:
        scenario = SavedScenario(name="Allocation missing capacity", parameters_json={"allocation": {}})
        db.add(scenario)
        db.flush()
        scenario_id = scenario.id
    def unexpected(*args, **kwargs):
        pytest.fail("No model call expected for incomplete allocation inputs.")
    monkeypatch.setattr(ollama_client, "generate_reply", unexpected)
    url = f"{DECISIONS}/workforce/{scenario_id}"
    response = client.post(f"{url}/evaluate", headers=headers)
    assert response.status_code == 200
    assert response.json()["recommendation"] is None
    assert {item["criterion"] for item in response.json()["findings"]} >= {"committed_hours", "week_start", "skill_id", "hours"}
    assert client.get(url, headers=headers).json() == []


def test_seeded_incomplete_allocation_withholds_recommendation_and_reviews_keep_records_unchanged(
    client, monkeypatch
):
    hr, _ = _login(client, "marcus.vance")

    with SessionLocal() as db:
        incomplete_id = db.scalar(
            select(SavedScenario.id).where(
                SavedScenario.name == INCOMPLETE_ALLOCATION_NAME
            )
        )
        candidate = db.scalar(select(Candidate).where(Candidate.email == "candidate.1.0@talent-pool.example"))
        emp = db.scalar(select(Employee).where(Employee.employee_code == "EMP-0005"))
        assert incomplete_id is not None and candidate is not None and emp is not None
        cand_id, before_stage = candidate.id, candidate.stage
        emp_id, before_position_id = emp.id, emp.position_id

    def unexpected(*args, **kwargs):
        pytest.fail("Incomplete allocation demo must not call Ollama.")

    monkeypatch.setattr(ollama_client, "generate_reply", unexpected)
    inc_res = client.post(f"{DECISIONS}/workforce/{incomplete_id}/evaluate", headers=hr)
    assert inc_res.status_code == 200, inc_res.text
    assert inc_res.json()["recommendation"] is None
    assert {f["criterion"] for f in inc_res.json()["findings"]} >= {
        "skill_id",
        "hours",
        "week_start",
        "committed_hours",
    }

    monkeypatch.setattr(
        ollama_client,
        "generate_reply",
        lambda _messages: "Recorded evidence summary for HR review.",
    )
    for kind, subject_id in (("recruitment", cand_id), ("talent", emp_id)):
        ev = client.post(f"{DECISIONS}/{kind}/{subject_id}/evaluate", headers=hr)
        assert ev.status_code == 200
        rec = ev.json()["recommendation"]
        assert rec is not None and rec["status"] == "PENDING"
        dec = client.post(
            f"{DECISIONS}/recommendations/{rec['id']}/decide",
            headers=hr,
            json={"decision": "ACCEPTED"},
        )
        assert dec.status_code == 200

    with SessionLocal() as db:
        assert db.get(Candidate, cand_id).stage == before_stage
        assert db.get(Employee, emp_id).position_id == before_position_id


@pytest.mark.parametrize("account", ["alex.rivera", "sarah.chen", "marcus.vance"])
def test_copilot_annual_leave_policy_accrual_possessive_refusal_and_ollama_503(client, monkeypatch, account):
    headers, _ = _login(client, account)
    question = {"question": "How many days of annual leave do full-time employees accrue per calendar year?"}

    def policy_answer(messages):
        prompt = messages[1]["content"]
        assert "annual-and-sick-leave-policy" in prompt
        assert "20 paid vacation days" in prompt
        return "Full-time employees accrue 20 paid vacation days per calendar year."

    monkeypatch.setattr(ollama_client, "generate_reply", policy_answer)
    res = client.post(COPILOT, headers=headers, json=question)
    assert res.status_code == 200, res.text
    body = res.json()
    assert "20" in body["answer"]
    assert any(s["title"] == "Annual, Sick & Parental Leave Policy" for s in body["sources"])

    # Possessive name payslip query for another employee must be declined without calling Ollama
    def fail_if_called(*args, **kwargs):
        pytest.fail("Possessive cross-employee payslip query must not call Ollama.")

    monkeypatch.setattr(ollama_client, "generate_reply", fail_if_called)
    declined = client.post(COPILOT, headers=headers, json={"question": "Show Sarah's latest payslip."})
    assert declined.status_code == 200
    assert "only view your own payslip" in declined.json()["answer"].lower()

    # When Ollama is offline, policy question returns 503 while Core HR balance still succeeds
    def raise_ollama_error(*args, **kwargs):
        raise ollama_client.OllamaError("Ollama offline")

    monkeypatch.setattr(ollama_client, "generate_reply", raise_ollama_error)
    assert client.post(COPILOT, headers=headers, json=question).status_code == 503
    balance_res = client.post(
        COPILOT, headers=headers, json={"question": "How many days of annual leave do I have left?"}
    )
    assert balance_res.status_code == 200
    assert [s["title"] for s in balance_res.json()["sources"]] == ["Core HR"]


def test_recruitment_without_cv_and_talent_without_assessments(client, monkeypatch):
    headers, _ = _login(client, "marcus.vance")

    def unexpected(*args, **kwargs):
        pytest.fail("No model call expected for missing candidate or employee assessments.")

    monkeypatch.setattr(ollama_client, "generate_reply", unexpected)
    with SessionLocal.begin() as db:
        candidate = db.scalar(select(Candidate).where(Candidate.email == "candidate.0.1@talent-pool.example"))
        candidate_id = candidate.id
        candidate.resume_summary = None
        employee_id = db.scalar(select(Employee.id).where(Employee.employee_code == "EMP-0004"))
        db.execute(delete(EmployeeSkill).where(EmployeeSkill.employee_id == employee_id))

    for kind, subject in (("recruitment", candidate_id), ("talent", employee_id)):
        response = client.post(f"{DECISIONS}/{kind}/{subject}/evaluate", headers=headers)
        assert response.status_code == 200
        assert response.json()["recommendation"] is None
        assert response.json()["findings"]
        assert {item["status"] for item in response.json()["findings"]} == {"UNKNOWN"}

