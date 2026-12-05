import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import gettempdir
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(gettempdir()) / 'hrm_test_phase0.db'}")

from app.core.database import SessionLocal  # noqa: E402
from app.core.enums import Role  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation import ollama_client  # noqa: E402
from app.modules.ai_automation.models import WorkflowRequest  # noqa: E402
from app.modules.auth.models import User  # noqa: E402
from app.modules.core_hr import time_leave_service  # noqa: E402
from app.modules.core_hr.models import Employee, LeaveRequest  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


WORKFLOWS = "/api/v1/ai/workflows"
NOTIFICATIONS = "/api/v1/ai/notifications"
LEAVES = "/api/v1/core-hr/leaves"
DOMAIN = "@enterprise-hrm.local"


@pytest.fixture(scope="module", autouse=True)
def seeded_workflows():
    seed_database(reset=True)
    with SessionLocal.begin() as db:
        sarah = db.scalar(select(User).where(User.email == f"sarah.chen{DOMAIN}"))
        elena = db.scalar(select(Employee).where(Employee.email == f"elena.rostova{DOMAIN}"))
        db.add(
            User(
                email=elena.email,
                employee_id=elena.id,
                password_hash=sarah.password_hash,
                role=Role.MANAGER.value,
            )
        )


@pytest.fixture(autouse=True)
def ollama_disabled(monkeypatch):
    def unavailable(*args, **kwargs):
        pytest.fail("Leave workflows must never call Ollama.")

    monkeypatch.setattr(ollama_client, "generate_reply", unavailable)


@pytest.fixture
def client():
    return TestClient(app)


def _login(client, account):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": f"{account}{DOMAIN}", "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200
    data = response.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["employee_id"]


def _submit_leave(client, headers, day):
    payload = {"leave_type": "ANNUAL", "start_date": day, "end_date": day}
    response = client.post(LEAVES, headers=headers, json=payload)
    assert response.status_code == 201
    return response.json()


def _balance(client, headers, employee_id):
    response = client.get(f"{LEAVES}/balance/{employee_id}", headers=headers)
    assert response.status_code == 200
    return response.json()["annual_leave_balance"]


@pytest.mark.parametrize(
    ("day", "decision", "through_workflows"),
    [("2030-01-10", "APPROVED", True), ("2030-01-11", "REJECTED", False)],
)
def test_leave_decision_notifies_only_request_owner(client, day, decision, through_workflows):
    employee, _ = _login(client, "alex.rivera")
    manager, _ = _login(client, "sarah.chen")
    hr_admin, _ = _login(client, "marcus.vance")
    leave = _submit_leave(client, employee, day)

    def notifications_for(headers):
        response = client.get(NOTIFICATIONS, headers=headers)
        assert response.status_code == 200
        return [item for item in response.json() if day in item["message"]]

    assert client.get(NOTIFICATIONS).status_code == 401
    assert notifications_for(employee) == []
    if through_workflows:
        decision_url = f"{WORKFLOWS}/{leave['workflow_request_id']}/decide"
    else:
        decision_url = f"{LEAVES}/{leave['id']}/decide"
    assert client.post(decision_url, headers=manager, json={"decision": decision}).status_code == 200
    assert client.post(decision_url, headers=manager, json={"decision": decision}).status_code == 409
    notification, = notifications_for(employee)
    assert decision.lower() in notification["message"]
    assert notification["read_at"] is None
    read_url = f"{NOTIFICATIONS}/{notification['id']}/read"

    for other in (manager, hr_admin):
        assert notifications_for(other) == []
        assert client.patch(read_url, headers=other).status_code == 404
    assert notifications_for(employee)[0]["read_at"] is None

    read = client.patch(read_url, headers=employee)
    assert read.status_code == 200
    assert read.json()["read_at"] is not None
    assert client.patch(read_url, headers=employee).json() == read.json()
    assert notifications_for(employee) == [read.json()]


def test_workflow_creation_and_approval(client):
    employee, employee_id = _login(client, "alex.rivera")
    manager, manager_id = _login(client, "sarah.chen")
    before = _balance(client, employee, employee_id)
    leave = _submit_leave(client, employee, "2030-01-07")
    workflow_id = leave["workflow_request_id"]

    retry = client.post(
        LEAVES,
        headers=employee,
        json={"leave_type": "ANNUAL", "start_date": "2030-01-07", "end_date": "2030-01-07"},
    )
    assert retry.status_code == 409
    tasks = client.get(WORKFLOWS, headers=manager)
    assert tasks.status_code == 200
    assert [task["id"] for task in tasks.json()].count(workflow_id) == 1
    with SessionLocal() as db:
        workflow = db.get(WorkflowRequest, workflow_id)
        assert workflow.requester_employee_id == employee_id
        assert workflow.approver_employee_id == manager_id

    decision_url = f"{WORKFLOWS}/{workflow_id}/decide"
    response = client.post(decision_url, headers=manager, json={"decision": "APPROVED"})
    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"
    assert response.json()["reviewed_by_employee_id"] == manager_id
    assert _balance(client, employee, employee_id) == before - leave["days"]
    assert workflow_id not in {task["id"] for task in client.get(WORKFLOWS, headers=manager).json()}
    for decision in ("APPROVED", "REJECTED"):
        assert client.post(decision_url, headers=manager, json={"decision": decision}).status_code == 409
    assert _balance(client, employee, employee_id) == before - leave["days"]
    with SessionLocal() as db:
        assert db.get(LeaveRequest, leave["id"]).status == "APPROVED"
        assert db.get(WorkflowRequest, workflow_id).status == "APPROVED"


def test_only_assigned_manager_can_decide_and_rejection_preserves_balance(client):
    employee, employee_id = _login(client, "alex.rivera")
    manager, _ = _login(client, "sarah.chen")
    unrelated_manager, _ = _login(client, "elena.rostova")
    assert client.get(WORKFLOWS, headers=employee).status_code == 403
    before = _balance(client, employee, employee_id)
    leave = _submit_leave(client, employee, "2030-01-08")
    workflow_id = leave["workflow_request_id"]
    tasks = client.get(WORKFLOWS, headers=unrelated_manager)
    assert tasks.status_code == 200
    assert workflow_id not in {task["id"] for task in tasks.json()}
    decision_url = f"{WORKFLOWS}/{workflow_id}/decide"
    unauthorized = client.post(decision_url, headers=unrelated_manager, json={"decision": "APPROVED"})
    assert unauthorized.status_code == 404
    assert _balance(client, employee, employee_id) == before

    rejection = client.post(decision_url, headers=manager, json={"decision": "REJECTED"})
    assert rejection.status_code == 200
    assert rejection.json()["status"] == "REJECTED"
    with SessionLocal() as db:
        assert db.get(LeaveRequest, leave["id"]).status == "REJECTED"
        assert db.get(WorkflowRequest, workflow_id).status == "REJECTED"
    assert _balance(client, employee, employee_id) == before


def test_simultaneous_decisions_across_workflows_and_core_hr(client, monkeypatch):
    employee, employee_id = _login(client, "alex.rivera")
    manager, _ = _login(client, "sarah.chen")
    before = _balance(client, employee, employee_id)
    leave = _submit_leave(client, employee, "2030-01-09")
    barrier = Barrier(2, timeout=5)
    transition = time_leave_service._transition_pending_leave

    def synchronized_transition(*args):
        barrier.wait()
        transition(*args)

    monkeypatch.setattr(time_leave_service, "_transition_pending_leave", synchronized_transition)

    def approve(url):
        return client.post(url, headers=manager, json={"decision": "APPROVED"}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                approve,
                (f"{WORKFLOWS}/{leave['workflow_request_id']}/decide", f"{LEAVES}/{leave['id']}/decide"),
            )
        )
    assert sorted(results) == [200, 409]
    assert _balance(client, employee, employee_id) == before - leave["days"]
    notifications = client.get(NOTIFICATIONS, headers=employee)
    assert notifications.status_code == 200
    assert len([item for item in notifications.json() if leave["start_date"] in item["message"]]) == 1
