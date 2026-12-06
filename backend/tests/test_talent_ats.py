"""Talent ATS, hiring and onboarding/offboarding demo scenarios."""

import base64

import pytest
from sqlalchemy import select

from app.core.events import event_bus
from app.modules.ai_automation import ollama_client
from app.modules.ai_automation.models import WorkflowRequest
from app.modules.auth.models import User
from app.modules.core_hr.models import EmployeeDocument


def test_employee_cannot_open_applicant_tracking(talent_demo_module):
    client = talent_demo_module.client
    headers, _user = talent_demo_module.login("alex.rivera@enterprise-hrm.local")
    res = client.get("/api/v1/talent/requisitions", headers=headers)
    assert res.status_code == 403


def test_manager_sees_only_own_department_requisitions(talent_demo_module):
    client = talent_demo_module.client
    manager_headers, _sarah = talent_demo_module.login("sarah.chen@enterprise-hrm.local")
    admin_headers, _marcus = talent_demo_module.login("marcus.vance@enterprise-hrm.local")

    admin_codes = {
        item["req_code"] for item in client.get("/api/v1/talent/requisitions", headers=admin_headers).json()["items"]
    }
    manager_res = client.get("/api/v1/talent/requisitions", headers=manager_headers)
    assert manager_res.status_code == 200
    manager_items = manager_res.json()["items"]
    manager_codes = {item["req_code"] for item in manager_items}
    assert "REQ-2026-01" in manager_codes
    assert "REQ-2026-05" in admin_codes
    assert "REQ-2026-05" not in manager_codes
    assert {item["department_name"] for item in manager_items} == {"Engineering"}

    hr_req = next(item for item in client.get("/api/v1/talent/requisitions", headers=admin_headers).json()["items"] if item["req_code"] == "REQ-2026-05")
    hidden = client.get(f"/api/v1/talent/requisitions/{hr_req['id']}/candidates", headers=manager_headers)
    assert hidden.status_code == 403

    create_res = client.post(
        "/api/v1/talent/requisitions",
        headers=manager_headers,
        json={
            "title": "Manager should not open this",
            "department_id": manager_items[0]["department_id"],
            "position_id": manager_items[0]["position_id"],
            "openings": 1,
        },
    )
    assert create_res.status_code == 403


def test_pipeline_match_score_scorecard_and_hire(talent_demo_module, monkeypatch):
    client = talent_demo_module.client
    def unavailable(*args, **kwargs):
        pytest.fail("Onboarding must never call Ollama.")

    monkeypatch.setattr(ollama_client, "generate_reply", unavailable)
    admin_headers, marcus = talent_demo_module.login("marcus.vance@enterprise-hrm.local")
    manager_headers, sarah = talent_demo_module.login("sarah.chen@enterprise-hrm.local")
    seed_reqs = client.get("/api/v1/talent/requisitions", headers=admin_headers).json()["items"]
    eng = next(item for item in seed_reqs if item["req_code"] == "REQ-2026-01")

    created = client.post(
        "/api/v1/talent/requisitions",
        headers=admin_headers,
        json={
            "title": "Platform Engineer",
            "department_id": eng["department_id"],
            "position_id": eng["position_id"],
            "openings": 1,
        },
    )
    assert created.status_code == 201, created.text
    requisition = created.json()
    assert requisition["status"] == "OPEN"
    assert requisition["req_code"].startswith("REQ-")

    held = client.patch(
        f"/api/v1/talent/requisitions/{requisition['id']}",
        headers=admin_headers,
        json={"status": "ON_HOLD"},
    )
    assert held.status_code == 200
    blocked = client.post(
        "/api/v1/talent/candidates",
        headers=admin_headers,
        json={
            "requisition_id": requisition["id"],
            "full_name": "Nora Collins",
            "email": "nora.collins@talent-pool.example",
            "resume_summary": "Python, TypeScript & React, and delivery.",
        },
    )
    assert blocked.status_code == 400
    client.patch(
        f"/api/v1/talent/requisitions/{requisition['id']}",
        headers=admin_headers,
        json={"status": "OPEN"},
    )

    added = client.post(
        "/api/v1/talent/candidates",
        headers=manager_headers,
        json={
            "requisition_id": requisition["id"],
            "full_name": "Nora Collins",
            "email": "nora.collins@talent-pool.example",
            "resume_summary": "Python, TypeScript & React, and delivery.",
        },
    )
    assert added.status_code == 201, added.text
    candidate = added.json()
    assert candidate["stage"] == "APPLIED"
    assert candidate["match_score"] == 66.7
    assert "Python" in candidate["matched_skills"]
    assert "SQL & Data Modeling" not in candidate["matched_skills"]

    jump = client.patch(
        f"/api/v1/talent/candidates/{candidate['id']}",
        headers=manager_headers,
        json={"stage": "OFFER"},
    )
    assert jump.status_code == 400

    early_card = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/scorecards",
        headers=manager_headers,
        json={"interviewer_employee_id": sarah["employee_id"], "score": 4, "notes": "Too early"},
    )
    assert early_card.status_code == 400

    early_hire = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/hire",
        headers=admin_headers,
        json={"first_name": "Nora", "last_name": "Collins", "base_salary": 140000},
    )
    assert early_hire.status_code == 400

    for stage in ("SCREENING", "INTERVIEW", "OFFER"):
        moved = client.patch(
            f"/api/v1/talent/candidates/{candidate['id']}",
            headers=manager_headers,
            json={"stage": stage},
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["stage"] == stage

    card = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/scorecards",
        headers=manager_headers,
        json={
            "interviewer_employee_id": sarah["employee_id"],
            "score": 5,
            "notes": "Strong systems design.",
        },
    )
    assert card.status_code == 201, card.text
    assert card.json()["scorecards"][0]["score"] == 5
    assert card.json()["scorecards"][0]["interviewer_name"] == "Sarah Chen"

    manager_hire = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/hire",
        headers=manager_headers,
        json={"first_name": "Nora", "last_name": "Collins", "base_salary": 140000},
    )
    assert manager_hire.status_code == 403

    before = len([evt for evt in event_bus.recent_events if evt.event_name == "candidate.hired"])
    hired = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/hire",
        headers=admin_headers,
        json={
            "first_name": "Nora",
            "last_name": "Collins",
            "base_salary": 140000,
            "work_arrangement": "HYBRID",
            "manager_id": sarah["employee_id"],
        },
    )
    assert hired.status_code == 200, hired.text
    body = hired.json()
    assert body["already_hired"] is False
    assert body["candidate"]["stage"] == "HIRED"
    assert body["candidate"]["hired_employee_id"] == body["employee_id"]
    assert body["employee_code"].startswith("EMP-")

    profile = client.get(f"/api/v1/core-hr/employees/{body['employee_id']}", headers=admin_headers)
    assert profile.status_code == 200
    profile_body = profile.json()
    assert profile_body["status"] == "ONBOARDING"
    assert profile_body["base_salary"] == 140000
    assert profile_body["email"] == "nora.collins@talent-pool.example"
    assert any(contract["change_type"] == "HIRE" for contract in profile_body.get("job_history", [])) or any(
        item.get("change_type") == "HIRE" for item in profile_body.get("history", [])
    )

    closed = client.get(f"/api/v1/talent/requisitions/{requisition['id']}", headers=admin_headers)
    assert closed.json()["status"] == "CLOSED"
    assert closed.json()["hired_count"] == 1

    again = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/hire",
        headers=admin_headers,
        json={"first_name": "Nora", "last_name": "Collins", "base_salary": 140000},
    )
    assert again.status_code == 200, again.text
    assert again.json()["already_hired"] is True
    assert again.json()["employee_id"] == body["employee_id"]

    hired_events = [evt for evt in event_bus.recent_events if evt.event_name == "candidate.hired"]
    assert len(hired_events) == before + 1
    assert hired_events[-1].payload["employee_id"] == body["employee_id"]
    assert marcus["role"] == "HR_ADMIN"

    reviews_url = "/api/v1/ai/workflows/onboarding"
    reviews = client.get(reviews_url, headers=admin_headers)
    assert reviews.status_code == 200
    task, = [item for item in reviews.json() if item["employee_id"] == body["employee_id"]]
    assert task["status"] == "PENDING"
    assert task["document_id"] is None
    assert task["documents"] == []
    task_url = f"{reviews_url}/{task['id']}"

    with talent_demo_module.sessions.begin() as db:
        event_bus.publish("candidate.hired", hired_events[-1].payload, db=db)
        event_bus.publish("candidate.hired", hired_events[-1].payload, db=db)
        hiring_admin = db.get(User, marcus["id"])
        db.add(
            User(
                email="other-hr@enterprise-hrm.local",
                password_hash=hiring_admin.password_hash,
                role="HR_ADMIN",
            )
        )
        unrelated_document_id = db.scalar(
            select(EmployeeDocument.id).where(EmployeeDocument.category == "CONTRACT")
        )
        task_ids = db.scalars(
            select(WorkflowRequest.id).where(
                WorkflowRequest.request_type == "ONBOARDING_DOCUMENT_REVIEW",
                WorkflowRequest.requester_employee_id == body["employee_id"],
            )
        ).all()
        assert task_ids == [task["id"]]
        assert unrelated_document_id is not None

    other_hr_headers, _ = talent_demo_module.login("other-hr@enterprise-hrm.local")
    assert client.get(reviews_url, headers=other_hr_headers).json() == []
    assert client.get(reviews_url, headers=manager_headers).status_code == 403
    assert client.post(f"{task_url}/complete", headers=other_hr_headers).status_code == 404
    assert client.post(f"{task_url}/complete", headers=manager_headers).status_code == 403
    assert client.post(f"{task_url}/complete", headers=admin_headers).status_code == 409
    assert client.get(f"{task_url}/preview", headers=admin_headers).json()["text"] is None
    assert client.get(f"{task_url}/preview", headers=other_hr_headers).status_code == 404
    assert client.get(f"{task_url}/preview", headers=manager_headers).status_code == 403
    wrong_document = client.patch(
        f"{task_url}/document", headers=admin_headers, json={"document_id": unrelated_document_id}
    )
    assert wrong_document.status_code == 404
    upload_url = f"/api/v1/core-hr/employees/{body['employee_id']}/documents"
    invalid_pdf = client.post(
        upload_url, headers=admin_headers, data={"title": "Invalid PDF", "category": "CONTRACT"},
        files={"file": ("contract.pdf", b"Not a PDF", "application/pdf")},
    )
    assert invalid_pdf.status_code == 400
    oversized = client.post(
        upload_url, headers=admin_headers, data={"title": "Large document", "category": "CONTRACT"},
        files={"file": ("contract.txt", b"a" * (5 * 1024 * 1024 + 1), "text/plain")},
    )
    assert oversized.status_code == 413

    uploaded = client.post(
        f"/api/v1/core-hr/employees/{body['employee_id']}/documents",
        headers=admin_headers,
        data={"title": "Onboarding contract", "category": "CONTRACT", "is_confidential": "true"},
        files={"file": ("contract.txt", b"Demo onboarding contract", "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    forbidden = client.patch(
        f"{task_url}/document", headers=other_hr_headers, json={"document_id": document_id}
    )
    assert forbidden.status_code == 404
    linked = client.patch(f"{task_url}/document", headers=admin_headers, json={"document_id": document_id})
    assert linked.status_code == 200, linked.text
    pending = next(item for item in client.get(reviews_url, headers=admin_headers).json() if item["id"] == task["id"])
    assert pending["status"] == "PENDING"
    assert pending["document_id"] == document_id
    assert [item["id"] for item in pending["documents"]] == [document_id]
    download_url = f"/api/v1/core-hr/documents/{document_id}/download"
    assert client.get(download_url, headers=admin_headers).content == b"Demo onboarding contract"
    assert client.get(download_url, headers=manager_headers).status_code == 403
    assert client.get(f"{task_url}/preview", headers=admin_headers).json()["text"] == "Demo onboarding contract"
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a5LsAAAAASUVORK5CYII="
    )
    scan = client.post(
        upload_url, headers=admin_headers, data={"title": "Scanned contract", "category": "CONTRACT"},
        files={"file": ("contract.png", png, "image/png")},
    )
    assert scan.status_code == 201, scan.text
    scanned_id = scan.json()["id"]
    assert client.patch(f"{task_url}/document", headers=admin_headers, json={"document_id": scanned_id}).status_code == 200
    manual = client.get(f"{task_url}/preview", headers=admin_headers).json()
    assert manual["text"] is None and "manual review" in manual["message"]
    completed = client.post(f"{task_url}/complete", headers=admin_headers)
    assert completed.status_code == 200, completed.text
    assert completed.json() == {"status": "APPROVED"}
    reviewed = next(item for item in client.get(reviews_url, headers=admin_headers).json() if item["id"] == task["id"])
    assert reviewed["status"] == "APPROVED"
    assert reviewed["document_id"] == scanned_id
    assert client.post(f"{task_url}/complete", headers=admin_headers).status_code == 409


def test_cv_upload_skill_ticks_and_position_info(talent_demo_module):
    client = talent_demo_module.client
    headers, _marcus = talent_demo_module.login("marcus.vance@enterprise-hrm.local")
    employee_headers, _alex = talent_demo_module.login("alex.rivera@enterprise-hrm.local")
    eng = next(
        item
        for item in client.get("/api/v1/talent/requisitions", headers=headers).json()["items"]
        if item["req_code"] == "REQ-2026-01"
    )
    detail = client.get(f"/api/v1/talent/requisitions/{eng['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    info = detail.json()
    assert info["position_level"]
    assert info["salary_max"] >= info["salary_min"]
    assert any(skill["name"] == "Python" for skill in info["skills"])

    readable = b"Experienced engineer with Python and TypeScript & React in production services."
    added = client.post(
        "/api/v1/talent/candidates/upload",
        headers=headers,
        data={
            "requisition_id": str(eng["id"]),
            "full_name": "Casey Brooks",
            "email": "casey.brooks@talent-pool.example",
            "phone": "555-0100",
        },
        files={"cv": ("casey.txt", readable, "text/plain")},
    )
    assert added.status_code == 201, added.text
    candidate = added.json()
    assert candidate["stage"] == "APPLIED"
    assert candidate["score_source"] == "FILE"
    assert candidate["phone"] == "555-0100"
    assert candidate["match_score"] == 66.7
    assert "Python" in candidate["matched_skills"]

    downloaded = client.get(f"/api/v1/talent/candidates/{candidate['id']}/cv", headers=headers)
    assert downloaded.status_code == 200
    assert b"Python" in downloaded.content
    assert client.get(f"/api/v1/talent/candidates/{candidate['id']}/cv", headers=employee_headers).status_code == 403

    short = client.post(
        "/api/v1/talent/candidates/upload",
        headers=headers,
        data={
            "requisition_id": str(eng["id"]),
            "full_name": "Riley Quinn",
            "email": "riley.quinn@talent-pool.example",
        },
        files={"cv": ("riley.txt", b"scan", "text/plain")},
    )
    assert short.status_code == 201, short.text
    manual = short.json()
    assert manual["score_source"] == "MANUAL"
    assert manual["match_score"] == 0.0

    ticked = client.put(
        f"/api/v1/talent/candidates/{manual['id']}/skill-ticks",
        headers=headers,
        json={"skill_names": ["Python"]},
    )
    assert ticked.status_code == 200, ticked.text
    assert ticked.json()["match_score"] == 33.3
    assert ticked.json()["matched_skills"] == ["Python"]

    blocked = client.put(
        f"/api/v1/talent/candidates/{candidate['id']}/skill-ticks",
        headers=headers,
        json={"skill_names": ["Python"]},
    )
    assert blocked.status_code == 400


def _hire_candidate(client, admin_headers, manager_headers, requisition, full_name, email, manager_id):
    added = client.post(
        "/api/v1/talent/candidates",
        headers=manager_headers or admin_headers,
        json={
            "requisition_id": requisition["id"],
            "full_name": full_name,
            "email": email,
            "resume_summary": "Python and delivery.",
        },
    )
    assert added.status_code == 201, added.text
    candidate = added.json()
    mover = manager_headers or admin_headers
    for stage in ("SCREENING", "INTERVIEW", "OFFER"):
        moved = client.patch(
            f"/api/v1/talent/candidates/{candidate['id']}",
            headers=mover,
            json={"stage": stage},
        )
        assert moved.status_code == 200, moved.text
    hire_body = {
        "first_name": full_name.split()[0],
        "last_name": full_name.split()[1],
        "base_salary": 120000,
    }
    if manager_id is not None:
        hire_body["manager_id"] = manager_id
    hired = client.post(
        f"/api/v1/talent/candidates/{candidate['id']}/hire",
        headers=admin_headers,
        json=hire_body,
    )
    assert hired.status_code == 200, hired.text
    return hired.json()


def test_hire_opens_onboarding_and_termination_opens_offboarding(talent_demo_module):
    client = talent_demo_module.client
    admin_headers, marcus = talent_demo_module.login("marcus.vance@enterprise-hrm.local")
    manager_headers, sarah = talent_demo_module.login("sarah.chen@enterprise-hrm.local")
    employee_headers, _alex = talent_demo_module.login("alex.rivera@enterprise-hrm.local")
    seed_reqs = client.get("/api/v1/talent/requisitions", headers=admin_headers).json()["items"]
    eng = next(item for item in seed_reqs if item["req_code"] == "REQ-2026-01")
    hr = next(item for item in seed_reqs if item["req_code"] == "REQ-2026-05")

    eng_managers = client.get(
        f"/api/v1/talent/requisitions/{eng['id']}/hire-managers",
        headers=admin_headers,
    )
    assert eng_managers.status_code == 200, eng_managers.text
    assert any(item["id"] == sarah["employee_id"] for item in eng_managers.json()["items"])
    hr_managers = client.get(
        f"/api/v1/talent/requisitions/{hr['id']}/hire-managers",
        headers=admin_headers,
    )
    assert hr_managers.status_code == 200, hr_managers.text
    assert all(item["id"] != sarah["employee_id"] for item in hr_managers.json()["items"])

    created = client.post(
        "/api/v1/talent/requisitions",
        headers=admin_headers,
        json={
            "title": "Checklist Engineer",
            "department_id": eng["department_id"],
            "position_id": eng["position_id"],
            "openings": 1,
        },
    )
    assert created.status_code == 201, created.text
    hired = _hire_candidate(
        client,
        admin_headers,
        manager_headers,
        created.json(),
        "Lina Ortega",
        "lina.ortega@talent-pool.example",
        sarah["employee_id"],
    )
    employee_id = hired["employee_id"]

    listed = client.get("/api/v1/talent/onboarding-checklists", headers=admin_headers)
    assert listed.status_code == 200, listed.text
    item = next(row for row in listed.json()["items"] if row["employee_id"] == employee_id)
    assert [task["owner_group"] for task in item["tasks"]] == ["HR", "IT", "DEPARTMENT"]
    assert item["tasks"][2]["assignee_name"] == "Sarah Chen"
    assert all(len(task["items"]) == 3 for task in item["tasks"])
    assert all(step["can_complete"] for task in item["tasks"] for step in task["items"])

    with talent_demo_module.sessions.begin() as db:
        event_bus.publish(
            "candidate.hired",
            {
                "candidate_id": hired["candidate"]["id"],
                "employee_id": employee_id,
                "hired_by_user_id": marcus["id"],
            },
            db=db,
        )
        workflows = db.scalars(
            select(WorkflowRequest.id).where(
                WorkflowRequest.request_type == "ONBOARDING_CHECKLIST",
                WorkflowRequest.requester_employee_id == employee_id,
            )
        ).all()
        assert len(workflows) == 1

    manager_view = client.get(
        f"/api/v1/talent/onboarding-checklists?employee_id={employee_id}",
        headers=manager_headers,
    )
    assert manager_view.status_code == 200
    department_task = next(task for task in manager_view.json()["items"][0]["tasks"] if task["owner_group"] == "DEPARTMENT")
    hr_task = next(task for task in manager_view.json()["items"][0]["tasks"] if task["owner_group"] == "HR")
    it_task = next(task for task in manager_view.json()["items"][0]["tasks"] if task["owner_group"] == "IT")
    assert all(step["can_complete"] for step in department_task["items"])
    assert all(not step["can_complete"] for step in hr_task["items"])

    hidden = client.get(
        f"/api/v1/talent/onboarding-checklists?employee_id={employee_id}",
        headers=employee_headers,
    )
    assert hidden.status_code == 403
    assert client.post(
        f"/api/v1/talent/onboarding-items/{hr_task['items'][0]['id']}/complete",
        headers=manager_headers,
    ).status_code == 403
    assert client.post(
        f"/api/v1/talent/onboarding-items/{department_task['items'][0]['id']}/complete",
        headers=employee_headers,
    ).status_code == 403

    for step in department_task["items"]:
        done = client.post(
            f"/api/v1/talent/onboarding-items/{step['id']}/complete",
            headers=manager_headers,
        )
        assert done.status_code == 200, done.text
    assert next(task for task in done.json()["tasks"] if task["id"] == department_task["id"])["status"] == "DONE"

    for task in (hr_task, it_task):
        for step in task["items"]:
            closed = client.post(
                f"/api/v1/talent/onboarding-items/{step['id']}/complete",
                headers=admin_headers,
            )
            assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "COMPLETE"
    assert client.post(
        f"/api/v1/talent/onboarding-items/{hr_task['items'][0]['id']}/complete",
        headers=admin_headers,
    ).status_code == 409

    profile = client.get(f"/api/v1/core-hr/employees/{employee_id}", headers=admin_headers)
    assert profile.json()["status"] == "ONBOARDING"

    hr_req = client.post(
        "/api/v1/talent/requisitions",
        headers=admin_headers,
        json={
            "title": "Checklist Partner",
            "department_id": hr["department_id"],
            "position_id": hr["position_id"],
            "openings": 1,
        },
    )
    assert hr_req.status_code == 201, hr_req.text
    blocked_manager = client.post(
        "/api/v1/talent/candidates",
        headers=admin_headers,
        json={
            "requisition_id": hr_req.json()["id"],
            "full_name": "Nora Wells",
            "email": "nora.wells@talent-pool.example",
            "resume_summary": "HR partner.",
        },
    )
    assert blocked_manager.status_code == 201, blocked_manager.text
    nora = blocked_manager.json()
    for stage in ("SCREENING", "INTERVIEW", "OFFER"):
        assert client.patch(
            f"/api/v1/talent/candidates/{nora['id']}",
            headers=admin_headers,
            json={"stage": stage},
        ).status_code == 200
    assert client.post(
        f"/api/v1/talent/candidates/{nora['id']}/hire",
        headers=admin_headers,
        json={
            "first_name": "Nora",
            "last_name": "Wells",
            "base_salary": 110000,
            "manager_id": sarah["employee_id"],
        },
    ).status_code == 400

    other = _hire_candidate(
        client,
        admin_headers,
        None,
        hr_req.json(),
        "Owen Blake",
        "owen.blake@talent-pool.example",
        None,
    )
    other_view = client.get(
        f"/api/v1/talent/onboarding-checklists?employee_id={other['employee_id']}",
        headers=manager_headers,
    )
    assert other_view.status_code == 403

    terminated = client.patch(
        f"/api/v1/core-hr/employees/{employee_id}",
        headers=admin_headers,
        json={"status": "TERMINATED", "termination_reason": "Checklist trial", "termination_date": profile.json()["hire_date"]},
    )
    assert terminated.status_code == 200, terminated.text
    assert terminated.json()["status"] == "TERMINATED"

    offboarding = client.get(
        f"/api/v1/talent/offboarding-checklists?employee_id={employee_id}",
        headers=admin_headers,
    )
    assert offboarding.status_code == 200, offboarding.text
    exit_list = offboarding.json()["items"][0]
    assert [task["owner_group"] for task in exit_list["tasks"]] == ["HR", "IT", "DEPARTMENT"]
    assert exit_list["tasks"][2]["assignee_name"] == "Sarah Chen"
    assert all(len(task["items"]) == 3 for task in exit_list["tasks"])

    with talent_demo_module.sessions.begin() as db:
        event_bus.publish("employee.offboarding_started", {"employee_id": employee_id}, db=db)
        event_bus.publish("employee.offboarding_started", {}, db=db)
        exit_workflows = db.scalars(
            select(WorkflowRequest.id).where(
                WorkflowRequest.request_type == "OFFBOARDING_CHECKLIST",
                WorkflowRequest.requester_employee_id == employee_id,
            )
        ).all()
        assert len(exit_workflows) == 1

    assert client.get(
        f"/api/v1/talent/offboarding-checklists?employee_id={employee_id}",
        headers=employee_headers,
    ).status_code == 403
    exit_department = next(task for task in exit_list["tasks"] if task["owner_group"] == "DEPARTMENT")
    for step in exit_department["items"]:
        exit_done = client.post(
            f"/api/v1/talent/offboarding-items/{step['id']}/complete",
            headers=manager_headers,
        )
        assert exit_done.status_code == 200, exit_done.text
    assert client.get(f"/api/v1/core-hr/employees/{employee_id}", headers=admin_headers).json()["status"] == "TERMINATED"


def test_employee_reads_only_own_onboarding_without_completion_actions(talent_demo):
    from app.modules.talent.checklist_service import ensure_onboarding_checklist

    client = talent_demo.client
    employee_headers, alex = talent_demo.login("alex.rivera")
    _, sarah = talent_demo.login("sarah.chen")
    with talent_demo.sessions() as db:
        ensure_onboarding_checklist(db, alex["employee_id"])
        ensure_onboarding_checklist(db, sarah["employee_id"])

    response = client.get("/api/v1/talent/onboarding-checklists", headers=employee_headers)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["employee_id"] for item in items] == [alex["employee_id"]]
    steps = [step for task in items[0]["tasks"] for step in task["items"]]
    assert len(steps) == 9 and not any(step["can_complete"] for step in steps)
    assert client.post(
        f"/api/v1/talent/onboarding-items/{steps[0]['id']}/complete", headers=employee_headers,
    ).status_code == 403
    assert client.get(
        "/api/v1/talent/onboarding-checklists", headers=employee_headers, params={"employee_id": sarah["employee_id"]},
    ).status_code == 403
    assert client.get("/api/v1/talent/offboarding-checklists", headers=employee_headers).json()["items"] == []
