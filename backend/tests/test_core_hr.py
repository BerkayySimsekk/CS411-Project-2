"""Module 1 (Core HR & Workforce Administration) Automated Functional, Security & Audit Regression Tests."""

import os
from pathlib import Path
import tempfile

_DEFAULT_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_phase0.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_DEFAULT_TEST_DB.as_posix()}")

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core.database import ACTIVE_DATABASE_URL, SessionLocal, engine  # noqa: E402
from app.core.enums import Role, WorkflowStatus  # noqa: E402
from app.core.events import event_bus  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation.models import WorkflowRequest  # noqa: E402
from app.modules.auth.models import User  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield


@pytest.fixture(scope="session", autouse=True)
def _cleanup_sqlite_test_files():
    yield
    engine.dispose()
    for candidate in (
        _DEFAULT_TEST_DB,
        Path(tempfile.gettempdir()) / "hrm_test_core_hr.db",
        Path(make_url(ACTIVE_DATABASE_URL).database or ""),
    ):
        if candidate.name.endswith(".db") and candidate.exists():
            try:
                candidate.unlink()
            except OSError:
                pass


client = TestClient(app)


def _login_headers(email: str) -> tuple[dict[str, str], dict]:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def test_hris_directory_privacy_pii_minimization_and_lifecycle():
    emp_headers, alex = _login_headers("alex.rivera@enterprise-hrm.local")
    mgr_headers, _sarah = _login_headers("sarah.chen@enterprise-hrm.local")
    admin_headers, marcus = _login_headers("marcus.vance@enterprise-hrm.local")

    # 1. Employee can browse sanitized company directory (no salary field)
    dir_res = client.get("/api/v1/core-hr/employees?limit=10", headers=emp_headers)
    assert dir_res.status_code == 200
    items = dir_res.json()["items"]
    assert len(items) == 10
    assert "base_salary" not in items[0]

    # 2. Employee viewing a peer's 360 profile gets redacted view (no salary/PII/contracts)
    elena_id = next(i["id"] for i in items if i["employee_code"] == "EMP-0001")
    peer_res = client.get(f"/api/v1/core-hr/employees/{elena_id}", headers=emp_headers)
    assert peer_res.status_code == 200
    peer_body = peer_res.json()
    assert peer_body["can_view_sensitive"] is False
    assert peer_body["base_salary"] is None
    assert peer_body["contracts"] == []
    assert peer_body["documents"] == []

    # 3. Employee viewing own profile sees strict PII & salary
    self_res = client.get(
        f"/api/v1/core-hr/employees/{alex['employee_id']}", headers=emp_headers
    )
    assert self_res.status_code == 200
    assert self_res.json()["can_view_sensitive"] is True
    assert self_res.json()["base_salary"] == 108000.0
    assert self_res.json()["national_id_masked"] is not None
    assert self_res.json()["date_of_birth"] is not None

    # 3b. Line Manager viewing direct report sees emergency contact & operational data,
    #     but strict PII (DOB, National ID, home address) is redacted!
    mgr_view = client.get(
        f"/api/v1/core-hr/employees/{alex['employee_id']}", headers=mgr_headers
    ).json()
    assert mgr_view["can_view_sensitive"] is True
    assert mgr_view["emergency_contact_name"] == "Maria Rivera"
    assert mgr_view["date_of_birth"] is None
    assert mgr_view["national_id_masked"] is None
    assert mgr_view["address"] is None

    # 4. Employee CANNOT create a new employee (403 Forbidden)
    depts = client.get("/api/v1/core-hr/departments", headers=admin_headers).json()
    eng_dept = next(d for d in depts if d["code"] == "ENG")
    hr_dept = next(d for d in depts if d["code"] == "HR")
    eng_positions = client.get(
        f"/api/v1/core-hr/positions?department_id={eng_dept['id']}", headers=admin_headers
    ).json()
    hr_positions = client.get(
        f"/api/v1/core-hr/positions?department_id={hr_dept['id']}", headers=admin_headers
    ).json()
    swe_pos = next(p for p in eng_positions if p["code"] == "ENG-SWE")
    sr_pos = next(p for p in eng_positions if p["code"] == "ENG-SR")
    hr_pos = hr_positions[0]

    payload = {
        "first_name": "Nadia",
        "last_name": "Kaya",
        "email": "nadia.kaya@enterprise-hrm.local",
        "hire_date": "2026-12-01",
        "department_id": eng_dept["id"],
        "position_id": swe_pos["id"],
        "manager_id": alex["employee_id"],
        "base_salary": 102000.0,
        "work_arrangement": "HYBRID",
    }
    assert client.post("/api/v1/core-hr/employees", json=payload, headers=emp_headers).status_code == 403

    # 4b. Department <-> Position mismatch rejected with 400
    mismatched_payload = {**payload, "position_id": hr_pos["id"]}
    assert (
        client.post(
            "/api/v1/core-hr/employees", json=mismatched_payload, headers=admin_headers
        ).status_code
        == 400
    )

    # 5. HR Admin creates employee -> auto-creates Contract + HIRE JobHistory
    created_res = client.post("/api/v1/core-hr/employees", json=payload, headers=admin_headers)
    assert created_res.status_code == 201, created_res.text
    nadia = created_res.json()
    assert len(nadia["contracts"]) == 1
    assert len(nadia["job_history"]) == 1
    assert nadia["job_history"][0]["change_type"] == "HIRE"

    # 6. HR Admin promotes Nadia -> auto-appends PROMOTION JobHistory AND syncs active Contract salary
    promo_res = client.patch(
        f"/api/v1/core-hr/employees/{nadia['id']}",
        json={
            "position_id": sr_pos["id"],
            "base_salary": 132000.0,
            "change_note": "Promoted to Senior Software Engineer",
        },
        headers=admin_headers,
    )
    assert promo_res.status_code == 200
    promo_body = promo_res.json()
    assert promo_body["base_salary"] == 132000.0
    assert promo_body["contracts"][0]["annual_salary"] == 132000.0
    assert any(h["change_type"] == "PROMOTION" for h in promo_body["job_history"])

    # 6b. HR Admin cannot terminate their own active admin account
    assert (
        client.patch(
            f"/api/v1/core-hr/employees/{marcus['employee_id']}",
            json={"status": "TERMINATED"},
            headers=admin_headers,
        ).status_code
        == 400
    )

    # 6c. Terminating an employee revokes linked User login immediately
    with SessionLocal() as db:
        nadia_user = User(
            email=nadia["email"],
            password_hash=hash_password(DEMO_PASSWORD),
            role=Role.EMPLOYEE.value,
            is_active=True,
            employee_id=nadia["id"],
        )
        db.add(nadia_user)
        db.commit()
        db.refresh(nadia_user)
        nadia_token = create_access_token(
            user_id=nadia_user.id, role=Role.EMPLOYEE, employee_id=nadia["id"]
        )
    nadia_headers = {"Authorization": f"Bearer {nadia_token}"}
    assert client.get("/api/v1/auth/me", headers=nadia_headers).status_code == 200

    term_res = client.patch(
        f"/api/v1/core-hr/employees/{nadia['id']}",
        json={"status": "TERMINATED", "termination_reason": "End of assignment"},
        headers=admin_headers,
    )
    assert term_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=nadia_headers).status_code == 401

    # Re-activating restores access
    react_res = client.patch(
        f"/api/v1/core-hr/employees/{nadia['id']}",
        json={"status": "ACTIVE"},
        headers=admin_headers,
    )
    assert react_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=nadia_headers).status_code == 200

    # 7. Cycle prevention: Nadia cannot be her own manager or manage her manager Alex
    assert (
        client.patch(
            f"/api/v1/core-hr/employees/{nadia['id']}",
            json={"manager_id": nadia["id"]},
            headers=admin_headers,
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/v1/core-hr/employees/{alex['employee_id']}",
            json={"manager_id": nadia["id"]},
            headers=admin_headers,
        ).status_code
        == 400
    )

    # 8. Document upload (local disk), extension validation, download & RBAC
    bad_upload = client.post(
        f"/api/v1/core-hr/employees/{nadia['id']}/documents",
        data={"title": "Malware", "category": "OTHER", "is_confidential": "false"},
        files={"file": ("bad.exe", b"MZ...", "application/octet-stream")},
        headers=admin_headers,
    )
    assert bad_upload.status_code == 400

    good_content = b"Signed NDA and Offer Letter for Nadia Kaya."
    up_res = client.post(
        f"/api/v1/core-hr/employees/{nadia['id']}/documents",
        data={"title": "Signed Offer Letter", "category": "CONTRACT", "is_confidential": "true"},
        files={"file": ("offer_letter.txt", good_content, "text/plain")},
        headers=admin_headers,
    )
    assert up_res.status_code == 201
    doc_id = up_res.json()["id"]

    dl_admin = client.get(f"/api/v1/core-hr/documents/{doc_id}/download", headers=admin_headers)
    assert dl_admin.status_code == 200
    assert dl_admin.content == good_content

    dl_emp = client.get(f"/api/v1/core-hr/documents/{doc_id}/download", headers=emp_headers)
    assert dl_emp.status_code == 403

    assert client.delete(f"/api/v1/core-hr/documents/{doc_id}", headers=admin_headers).status_code == 204


def test_organization_and_position_management():
    emp_headers, _ = _login_headers("alex.rivera@enterprise-hrm.local")
    admin_headers, _ = _login_headers("marcus.vance@enterprise-hrm.local")

    emp_depts = client.get("/api/v1/core-hr/departments", headers=emp_headers).json()
    assert emp_depts[0]["annual_salary_spend"] is None

    emp_pos = client.get("/api/v1/core-hr/positions", headers=emp_headers).json()
    assert emp_pos[0]["min_salary"] is None

    chart = client.get("/api/v1/core-hr/org-chart", headers=emp_headers).json()
    assert chart["total_active_employees"] > 100
    assert len(chart["reporting_tree"]) >= 2
    assert len(chart["department_tree"]) >= 1

    d_res = client.post(
        "/api/v1/core-hr/departments",
        json={"code": "DATA", "name": "Data Science", "annual_budget": 900000.0},
        headers=admin_headers,
    )
    assert d_res.status_code == 201
    dept_id = d_res.json()["id"]

    assert (
        client.patch(
            f"/api/v1/core-hr/departments/{dept_id}",
            json={"parent_department_id": dept_id},
            headers=admin_headers,
        ).status_code
        == 400
    )

    bad_pos = client.post(
        "/api/v1/core-hr/positions",
        json={
            "code": "DATA-ML",
            "title": "ML Engineer",
            "department_id": dept_id,
            "min_salary": 180000,
            "max_salary": 120000,
        },
        headers=admin_headers,
    )
    assert bad_pos.status_code == 422

    p_res = client.post(
        "/api/v1/core-hr/positions",
        json={
            "code": "DATA-ML",
            "title": "ML Engineer",
            "department_id": dept_id,
            "level": "SENIOR",
            "min_salary": 130000,
            "max_salary": 170000,
            "approved_headcount": 4,
            "is_critical_role": True,
        },
        headers=admin_headers,
    )
    assert p_res.status_code == 201
    pos_id = p_res.json()["id"]

    assert client.delete(f"/api/v1/core-hr/departments/{dept_id}", headers=admin_headers).status_code == 409
    assert client.delete(f"/api/v1/core-hr/positions/{pos_id}", headers=admin_headers).status_code == 204
    assert client.delete(f"/api/v1/core-hr/departments/{dept_id}", headers=admin_headers).status_code == 204


def test_time_attendance_leave_cancellation_and_bidirectional_workflow_sync():
    emp_headers, alex = _login_headers("alex.rivera@enterprise-hrm.local")
    mgr_headers, sarah = _login_headers("sarah.chen@enterprise-hrm.local")
    admin_headers, _ = _login_headers("marcus.vance@enterprise-hrm.local")

    # 1. SQL Attendance summary for HR Admin reflects ALL seeded logs (>600 rows, no 500-row truncation)
    admin_att_summary = client.get(
        "/api/v1/core-hr/attendance/summary", headers=admin_headers
    ).json()
    assert admin_att_summary["total_logs"] >= 640

    # 2. Clock-in & duplicate guard -> Clock-out
    ci = client.post("/api/v1/core-hr/attendance/clock-in", json={"work_arrangement": "REMOTE"}, headers=emp_headers)
    assert ci.status_code == 201
    assert client.post("/api/v1/core-hr/attendance/clock-in", json={}, headers=emp_headers).status_code == 409

    co = client.post("/api/v1/core-hr/attendance/clock-out", json={"notes": "Sprint review done"}, headers=emp_headers)
    assert co.status_code == 200
    assert co.json()["hours_worked"] >= 0.25

    # 3. Employee submits and cancels a PENDING leave request
    temp_lv = client.post(
        "/api/v1/core-hr/leaves",
        json={"leave_type": "ANNUAL", "start_date": "2027-03-01", "end_date": "2027-03-02"},
        headers=emp_headers,
    )
    assert temp_lv.status_code == 201
    assert (
        client.delete(
            f"/api/v1/core-hr/leaves/{temp_lv.json()['id']}", headers=emp_headers
        ).status_code
        == 204
    )

    # 4. Submit valid leave request (Mon 2027-02-01 to Wed 2027-02-03 = 3 business days)
    bal_before = client.get(
        f"/api/v1/core-hr/leaves/balance/{alex['employee_id']}", headers=emp_headers
    ).json()["annual_leave_balance"]

    lv_res = client.post(
        "/api/v1/core-hr/leaves",
        json={
            "leave_type": "ANNUAL",
            "start_date": "2027-02-01",
            "end_date": "2027-02-03",
            "reason": "Winter break",
        },
        headers=emp_headers,
    )
    assert lv_res.status_code == 201, lv_res.text
    leave = lv_res.json()
    assert leave["days"] == 3.0
    assert leave["workflow_request_id"] is not None

    # Overlapping leave blocked (409)
    overlap_res = client.post(
        "/api/v1/core-hr/leaves",
        json={"leave_type": "ANNUAL", "start_date": "2027-02-02", "end_date": "2027-02-04"},
        headers=emp_headers,
    )
    assert overlap_res.status_code == 409

    # Employee cannot approve their own leave (403)
    assert (
        client.post(
            f"/api/v1/core-hr/leaves/{leave['id']}/decide",
            json={"decision": "APPROVED"},
            headers=emp_headers,
        ).status_code
        == 403
    )

    # Manager (Sarah) approves direct report Alex's leave -> deducts balance + syncs WorkflowRequest
    dec_res = client.post(
        f"/api/v1/core-hr/leaves/{leave['id']}/decide",
        json={"decision": "APPROVED", "comment": "Enjoy!"},
        headers=mgr_headers,
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "APPROVED"

    # Cannot cancel an already APPROVED leave (409)
    assert (
        client.delete(f"/api/v1/core-hr/leaves/{leave['id']}", headers=emp_headers).status_code
        == 409
    )

    bal_after = client.get(
        f"/api/v1/core-hr/leaves/balance/{alex['employee_id']}", headers=emp_headers
    ).json()["annual_leave_balance"]
    assert bal_after == pytest.approx(bal_before - 3.0, abs=0.01)

    with SessionLocal() as db:
        wf = db.get(WorkflowRequest, leave["workflow_request_id"])
        assert wf is not None
        assert wf.status == WorkflowStatus.APPROVED.value

    # 5. Bidirectional Workflow Sync: simulate Module 4 deciding a Leave workflow via event_bus
    lv2_res = client.post(
        "/api/v1/core-hr/leaves",
        json={"leave_type": "SICK", "start_date": "2027-04-05", "end_date": "2027-04-06"},
        headers=emp_headers,
    )
    assert lv2_res.status_code == 201
    lv2 = lv2_res.json()
    sick_before = client.get(
        f"/api/v1/core-hr/leaves/balance/{alex['employee_id']}", headers=emp_headers
    ).json()["sick_leave_balance"]

    with SessionLocal() as db:
        event_bus.publish(
            "workflow.decided",
            {
                "workflow_request_id": lv2["workflow_request_id"],
                "status": "APPROVED",
                "reviewer_employee_id": sarah["employee_id"],
                "comment": "Auto-approved via Module 4 workflow rule",
            },
            db=db,
        )
        db.commit()

    sick_after = client.get(
        f"/api/v1/core-hr/leaves/balance/{alex['employee_id']}", headers=emp_headers
    ).json()["sick_leave_balance"]
    assert sick_after == pytest.approx(sick_before - 2.0, abs=0.01)


def test_payroll_engine_benefits_and_statutory_reporting():
    emp_headers, alex = _login_headers("alex.rivera@enterprise-hrm.local")
    admin_headers, _ = _login_headers("marcus.vance@enterprise-hrm.local")

    assert (
        client.post(
            "/api/v1/core-hr/payroll/run",
            json={"pay_period": "2026-12", "dry_run": True, "finalize": True},
            headers=emp_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/core-hr/payroll/statutory-report?pay_period=2026-11",
            headers=emp_headers,
        ).status_code
        == 403
    )

    dry_res = client.post(
        "/api/v1/core-hr/payroll/run",
        json={"pay_period": "2026-12", "default_bonus_pct": 5.0, "dry_run": True, "finalize": True},
        headers=admin_headers,
    )
    assert dry_res.status_code == 200
    dry_body = dry_res.json()
    assert dry_body["dry_run"] is True
    assert dry_body["employee_count"] > 100
    sample = dry_body["records"][0]
    assert sample["gross_pay"] == pytest.approx(
        sample["base_pay"] + sample["overtime_pay"] + sample["bonus"], abs=0.02
    )
    assert sample["net_pay"] == pytest.approx(
        sample["gross_pay"] - sample["deductions"], abs=0.02
    )

    run_res = client.post(
        "/api/v1/core-hr/payroll/run",
        json={"pay_period": "2026-12", "default_bonus_pct": 5.0, "dry_run": False, "finalize": True},
        headers=admin_headers,
    )
    assert run_res.status_code == 200
    assert run_res.json()["dry_run"] is False

    dup_res = client.post(
        "/api/v1/core-hr/payroll/run",
        json={"pay_period": "2026-12", "dry_run": False, "finalize": True},
        headers=admin_headers,
    )
    assert dup_res.status_code == 409

    stat_res = client.get(
        "/api/v1/core-hr/payroll/statutory-report?pay_period=2026-12",
        headers=admin_headers,
    )
    assert stat_res.status_code == 200
    assert stat_res.json()["total_net_disbursed"] == pytest.approx(
        run_res.json()["total_net_pay"], abs=0.05
    )

    csv_res = client.get(
        "/api/v1/core-hr/payroll/statutory-report/csv?pay_period=2026-12",
        headers=admin_headers,
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "TOTAL" in csv_res.text

    all_dec = client.get(
        "/api/v1/core-hr/payroll/records?pay_period=2026-12", headers=admin_headers
    ).json()
    alex_slip = next(r for r in all_dec if r["employee_id"] == alex["employee_id"])
    other_slip = next(r for r in all_dec if r["employee_id"] != alex["employee_id"])

    assert client.get(f"/api/v1/core-hr/payroll/records/{alex_slip['id']}", headers=emp_headers).status_code == 200
    assert client.get(f"/api/v1/core-hr/payroll/records/{other_slip['id']}", headers=emp_headers).status_code == 403


def test_ess_portal_requests_and_audit_logs():
    emp_headers, _alex = _login_headers("alex.rivera@enterprise-hrm.local")
    mgr_headers, _sarah = _login_headers("sarah.chen@enterprise-hrm.local")
    admin_headers, _ = _login_headers("marcus.vance@enterprise-hrm.local")

    ess_res = client.get("/api/v1/core-hr/ess/dashboard", headers=emp_headers)
    assert ess_res.status_code == 200
    assert ess_res.json()["profile"]["employee_code"] == "EMP-0004"

    upd = client.patch(
        "/api/v1/core-hr/ess/profile",
        json={"phone": "+1-555-7777", "address": "500 Congress Ave, Austin, TX"},
        headers=emp_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "+1-555-7777"

    req_res = client.post(
        "/api/v1/core-hr/ess/requests",
        json={
            "request_type": "WORK_ARRANGEMENT_CHANGE",
            "subject": "Switch to Hybrid schedule",
            "details": "Relocating closer to HQ for Tuesday-Thursday collaboration.",
            "requested_value": "HYBRID",
        },
        headers=emp_headers,
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]

    app_res = client.post(
        f"/api/v1/core-hr/ess/requests/{req_id}/decide",
        json={"decision": "APPROVED", "comment": "Welcome back to HQ!"},
        headers=mgr_headers,
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "APPROVED"

    refreshed = client.get("/api/v1/core-hr/ess/dashboard", headers=emp_headers).json()
    assert refreshed["profile"]["work_arrangement"] == "HYBRID"

    assert client.get("/api/v1/core-hr/audit-logs", headers=emp_headers).status_code == 403
    logs_res = client.get("/api/v1/core-hr/audit-logs", headers=admin_headers)
    assert logs_res.status_code == 200
    assert len(logs_res.json()) >= 5
