"""Regression tests for Core HR fixes found during role-based use-case testing."""

import os
from datetime import date
from pathlib import Path
import tempfile

_DEFAULT_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_phase0.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_DEFAULT_TEST_DB.as_posix()}")

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation.models import WorkflowRequest  # noqa: E402
from app.modules.core_hr.payroll_service import (  # noqa: E402
    _calculate_progressive_monthly_tax,
    _calculate_social_security,
)
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402

client = TestClient(app)

ALEX = "alex.rivera@enterprise-hrm.local"
SARAH = "sarah.chen@enterprise-hrm.local"
MARCUS = "marcus.vance@enterprise-hrm.local"


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield


def _login(email: str) -> tuple[dict[str, str], dict]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def _add_months(d: date, months: int) -> date:
    idx = d.year * 12 + (d.month - 1) + months
    return date(idx // 12, idx % 12 + 1, 1)


def _position(admin_headers: dict, dept_code: str, pos_code: str) -> tuple[dict, dict]:
    depts = client.get("/api/v1/core-hr/departments", headers=admin_headers).json()
    dept = next(d for d in depts if d["code"] == dept_code)
    positions = client.get(
        f"/api/v1/core-hr/positions?department_id={dept['id']}", headers=admin_headers
    ).json()
    return dept, next(p for p in positions if p["code"] == pos_code)


def test_employee_cannot_delete_hr_issued_or_confidential_documents():
    emp_headers, alex = _login(ALEX)
    admin_headers, _ = _login(MARCUS)
    alex_id = alex["employee_id"]

    confidential = client.post(
        f"/api/v1/core-hr/employees/{alex_id}/documents",
        data={"title": "Performance Plan", "category": "OTHER", "is_confidential": "true"},
        files={"file": ("pip.txt", b"confidential", "text/plain")},
        headers=admin_headers,
    )
    assert confidential.status_code == 201
    conf_id = confidential.json()["id"]
    assert client.delete(f"/api/v1/core-hr/documents/{conf_id}", headers=emp_headers).status_code == 403

    profile = client.get(f"/api/v1/core-hr/employees/{alex_id}", headers=emp_headers).json()
    agreement = next(d for d in profile["documents"] if d["category"] == "CONTRACT")
    assert client.delete(f"/api/v1/core-hr/documents/{agreement['id']}", headers=emp_headers).status_code == 403

    own = client.post(
        f"/api/v1/core-hr/employees/{alex_id}/documents",
        data={"title": "My Certificate", "category": "CERTIFICATE", "is_confidential": "false"},
        files={"file": ("cert.txt", b"mine", "text/plain")},
        headers=emp_headers,
    )
    assert own.status_code == 201
    assert own.json()["uploaded_by_user_id"] == alex["id"]
    assert client.delete(f"/api/v1/core-hr/documents/{own.json()['id']}", headers=emp_headers).status_code == 204
    assert client.delete(f"/api/v1/core-hr/documents/{conf_id}", headers=admin_headers).status_code == 204


def test_lateral_move_is_transfer_and_rehire_restores_contract_and_benefits():
    admin_headers, _ = _login(MARCUS)
    eng, swe = _position(admin_headers, "ENG", "ENG-SWE")
    prd, pm = _position(admin_headers, "PRD", "PRD-PM")

    created = client.post(
        "/api/v1/core-hr/employees",
        json={
            "first_name": "Rehire",
            "last_name": "Candidate",
            "email": "rehire.candidate@enterprise-hrm.local",
            "hire_date": "2025-01-06",
            "department_id": eng["id"],
            "position_id": swe["id"],
            "base_salary": 100000.0,
            "work_arrangement": "HYBRID",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    emp_id = created.json()["id"]
    url = f"/api/v1/core-hr/employees/{emp_id}"

    plans = client.get("/api/v1/core-hr/benefits/plans?active_only=true", headers=admin_headers).json()
    medical = next(p for p in plans if p["code"] == "MED-PREM")
    assert client.post(
        "/api/v1/core-hr/benefits/enrollments",
        json={"employee_id": emp_id, "benefit_plan_id": medical["id"], "coverage_tier": "EMPLOYEE_ONLY"},
        headers=admin_headers,
    ).status_code == 201

    # Lateral move to another department/position at the same pay -> TRANSFER, not PROMOTION
    moved = client.patch(url, json={"department_id": prd["id"], "position_id": pm["id"]}, headers=admin_headers)
    assert moved.status_code == 200
    body = moved.json()
    assert body["job_history"][0]["change_type"] == "TRANSFER"
    assert body["last_promotion_date"] is None

    # Pay change only -> SALARY_ADJUSTMENT
    raised = client.patch(url, json={"base_salary": 110000.0}, headers=admin_headers).json()
    assert raised["job_history"][0]["change_type"] == "SALARY_ADJUSTMENT"

    # Termination date validation and explicit date
    assert client.patch(
        url, json={"status": "TERMINATED", "termination_date": "2024-01-01"}, headers=admin_headers
    ).status_code == 400
    terminated = client.patch(
        url,
        json={"status": "TERMINATED", "termination_date": "2026-11-30", "termination_reason": "Relocation"},
        headers=admin_headers,
    ).json()
    assert terminated["termination_date"] == "2026-11-30"
    assert all(c["status"] == "TERMINATED" for c in terminated["contracts"])
    active_benefits = client.get(
        f"/api/v1/core-hr/benefits/enrollments?employee_id={emp_id}", headers=admin_headers
    ).json()
    assert active_benefits == []

    # Re-hire -> REHIRE history, new active contract, suspended benefits restored
    rehired = client.patch(url, json={"status": "ACTIVE"}, headers=admin_headers).json()
    assert rehired["job_history"][0]["change_type"] == "REHIRE"
    assert rehired["termination_date"] is None
    active_contracts = [c for c in rehired["contracts"] if c["status"] == "ACTIVE"]
    assert len(active_contracts) == 1
    assert active_contracts[0]["annual_salary"] == 110000.0
    restored = client.get(
        f"/api/v1/core-hr/benefits/enrollments?employee_id={emp_id}", headers=admin_headers
    ).json()
    assert [b["plan_code"] for b in restored] == ["MED-PREM"]


def test_cancelled_leave_is_kept_and_workflow_marked_cancelled():
    emp_headers, alex = _login(ALEX)
    leave = client.post(
        "/api/v1/core-hr/leaves",
        json={"leave_type": "ANNUAL", "start_date": "2027-04-05", "end_date": "2027-04-06"},
        headers=emp_headers,
    )
    assert leave.status_code == 201
    leave_body = leave.json()
    assert client.delete(f"/api/v1/core-hr/leaves/{leave_body['id']}", headers=emp_headers).status_code == 204

    mine = client.get("/api/v1/core-hr/leaves?scope=mine", headers=emp_headers).json()
    cancelled = next(lv for lv in mine if lv["id"] == leave_body["id"])
    assert cancelled["status"] == "CANCELLED"

    with SessionLocal() as db:
        wf = db.get(WorkflowRequest, leave_body["workflow_request_id"])
        assert wf.status == "CANCELLED"

    # Cancelled leave no longer blocks the same dates
    again = client.post(
        "/api/v1/core-hr/leaves",
        json={"leave_type": "ANNUAL", "start_date": "2027-04-05", "end_date": "2027-04-06"},
        headers=emp_headers,
    )
    assert again.status_code == 201
    client.delete(f"/api/v1/core-hr/leaves/{again.json()['id']}", headers=emp_headers)


def test_qualification_changes_are_audited():
    emp_headers, alex = _login(ALEX)
    admin_headers, _ = _login(MARCUS)
    added = client.post(
        f"/api/v1/core-hr/employees/{alex['employee_id']}/qualifications",
        json={"qualification_type": "LICENSE", "title": "Audit Probe License", "institution": "Test Board"},
        headers=emp_headers,
    )
    assert added.status_code == 201
    assert client.delete(
        f"/api/v1/core-hr/employees/{alex['employee_id']}/qualifications/{added.json()['id']}",
        headers=emp_headers,
    ).status_code == 204

    actions = [log["action"] for log in client.get("/api/v1/core-hr/audit-logs?limit=50", headers=admin_headers).json()]
    assert "QUALIFICATION_ADDED" in actions
    assert "QUALIFICATION_REMOVED" in actions


def test_work_arrangement_request_for_current_arrangement_is_rejected():
    emp_headers, _ = _login(ALEX)  # Alex is REMOTE in the seed
    res = client.post(
        "/api/v1/core-hr/ess/requests",
        json={
            "request_type": "WORK_ARRANGEMENT_CHANGE",
            "subject": "No-op change",
            "details": "Already remote.",
            "requested_value": "REMOTE",
        },
        headers=emp_headers,
    )
    assert res.status_code == 400


def test_payroll_period_guards_and_paid_date_never_in_future():
    admin_headers, _ = _login(MARCUS)
    today = date.today()
    current = _month_start(today)
    next_month = _add_months(current, 1)
    too_far = _add_months(current, 2)

    def run(period: date, dry_run: bool):
        return client.post(
            "/api/v1/core-hr/payroll/run",
            json={"pay_period": f"{period:%Y-%m}", "dry_run": dry_run, "finalize": True},
            headers=admin_headers,
        )

    assert run(next_month, dry_run=True).status_code == 200
    assert run(next_month, dry_run=False).status_code == 400
    assert run(too_far, dry_run=True).status_code == 400

    finalized = run(current, dry_run=False)
    assert finalized.status_code == 200, finalized.text
    assert all(date.fromisoformat(r["paid_date"]) <= today for r in finalized.json()["records"])


def test_department_budget_hidden_from_employees():
    emp_headers, _ = _login(ALEX)
    depts = client.get("/api/v1/core-hr/departments", headers=emp_headers).json()
    assert depts and all(d["annual_budget"] is None for d in depts)


def test_seed_data_is_internally_consistent():
    admin_headers, _ = _login(MARCUS)
    for p in client.get("/api/v1/core-hr/positions", headers=admin_headers).json():
        assert p["filled_headcount"] <= p["approved_headcount"], p["code"]
    for d in client.get("/api/v1/core-hr/departments", headers=admin_headers).json():
        assert d["budget_utilization_pct"] < 100, d["code"]
        assert d["head_employee_id"] is not None, d["code"]

    records = client.get("/api/v1/core-hr/payroll/records?pay_period=2026-11", headers=admin_headers).json()
    assert records
    for r in records:
        assert r["social_security"] == _calculate_social_security(r["gross_pay"])
        assert r["tax_withheld"] == _calculate_progressive_monthly_tax(r["gross_pay"])

    elena = client.get("/api/v1/core-hr/employees/1", headers=admin_headers).json()
    assert len(elena["direct_reports"]) < 25
    sarah = client.get("/api/v1/core-hr/employees/3", headers=admin_headers).json()
    assert len(sarah["direct_reports"]) == 8
