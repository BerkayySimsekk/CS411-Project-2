from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from uuid import uuid4

from pypdf import PdfReader
from sqlalchemy import delete, func, select

from app.modules.core_hr.models import Employee
from app.modules.talent.models import EmployeeSkill, PositionSkill

BASE = "/api/v1/talent/learning"


def test_department_course_draft_returns_to_hr_then_opens_for_enrollment(talent_demo):
    client = talent_demo.client
    base = BASE
    author = f"{base}/authoring/courses"

    alex, alex_user = talent_demo.login("alex.rivera")
    sarah, sarah_user = talent_demo.login("sarah.chen")
    hr, _ = talent_demo.login("marcus.vance")
    alex_id, sarah_id = alex_user["employee_id"], sarah_user["employee_id"]
    with talent_demo.sessions() as db:
        department_id = db.get(Employee, sarah_id).department_id

    assert client.get(author, headers=alex).status_code == 403
    skills = client.get(f"{base}/authoring/skills", headers=sarah).json()
    assert skills
    legacy = client.get(f"{base}/courses", headers=alex).json()
    assert legacy
    payload = {"code": "sql-demo", "title": "SQL from draft", "skill_ids": [skills[0]["id"]]}
    assert client.post(author, headers=alex, json=payload).status_code == 403
    assert client.post(author, headers=sarah, json={**payload, "department_id": department_id + 100}).status_code == 403
    assert client.post(author, headers=sarah, json={**payload, "certificate_issuer": "Not allowed"}).status_code == 403
    assert client.post(author, headers=sarah, json={**payload, "skill_ids": [999999]}).status_code == 422

    created = client.post(author, headers=sarah, json=payload)
    assert created.status_code == 201, created.text
    draft = created.json()
    cid = draft["id"]
    assert draft["status"] == "DRAFT" and draft["department_id"] == department_id
    assert client.post(author, headers=hr, json={**payload, "code": "SQL-DEMO"}).status_code == 409
    company = client.post(author, headers=hr, json={**payload, "code": "HR-DEMO"}).json()
    manager_list = client.get(author, headers=sarah)
    assert manager_list.status_code == 200 and [item["id"] for item in manager_list.json()] == [cid], manager_list.text
    assert client.put(f"{author}/{company['id']}", headers=sarah, json={**payload, "revision": 1}).status_code == 404
    assert client.get(f"{base}/courses", headers=alex).json() == legacy
    enrollment_path = f"{base}/employees/{alex_id}/enrollments"
    assert client.post(enrollment_path, headers=alex, json={"course_id": cid}).status_code == 404

    exam = f"{base}/courses/{cid}/assessment"
    exam_draft = client.put(f"{exam}/editor", headers=sarah, json={
        "passing_score": 100, "questions": [{"prompt": "Choose A", "options": ["A", "B"], "correct_option": 0}]
    })
    assert exam_draft.status_code == 200, exam_draft.text
    assert client.post(f"{exam}/publish", headers=hr, json={"version": 1, "revision": 1}).status_code == 409
    decision_path = f"{author}/{cid}/decision"

    def decide(headers, action, revision, **extras):
        return client.post(decision_path, headers=headers, json={"action": action, "revision": revision, **extras})

    assert decide(sarah, "PUBLISH", 1).status_code == 403
    submitted = decide(sarah, "SUBMIT", 1)
    assert submitted.status_code == 200 and submitted.json()["status"] == "PENDING_REVIEW", submitted.text
    assert client.put(f"{author}/{cid}", headers=sarah, json={**payload, "revision": 2}).status_code == 409
    assert decide(hr, "RETURN", 2).status_code == 422
    returned = decide(hr, "RETURN", 2, note="Explain what learners should practice.")
    assert returned.status_code == 200 and returned.json()["review_note"], returned.text
    edited = client.put(f"{author}/{cid}", headers=sarah, json={**payload, "revision": 3, "description": "Practice filtering rows."})
    assert edited.status_code == 200, edited.text
    assert decide(sarah, "SUBMIT", 4).status_code == 200
    assert decide(hr, "PUBLISH", 4).status_code == 409
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: decide(hr, "PUBLISH", 5).status_code, range(2)))
    assert sorted(results) == [200, 409], results
    published = next(c for c in client.get(f"{base}/courses", headers=alex).json() if c["id"] == cid)
    assert published["description"] == "Practice filtering rows."
    assert [skill["id"] for skill in published["skills"]] == payload["skill_ids"]
    assert client.post(enrollment_path, headers=alex, json={"course_id": cid}).status_code == 201
    assert client.post(f"{exam}/publish", headers=hr, json={"version": 1, "revision": 1}).status_code == 200

def test_assessment_retry_approval_updates_skill_and_issues_one_pdf(talent_demo):
    client = talent_demo.client
    alex, alex_user = talent_demo.login("alex.rivera")
    sarah, _ = talent_demo.login("sarah.chen")
    hr, _ = talent_demo.login("marcus.vance")
    employee_id = alex_user["employee_id"]
    with talent_demo.sessions.begin() as db:
        employee = db.get(Employee, employee_id)
        requirements = db.scalars(select(PositionSkill).where(
            PositionSkill.position_id == employee.position_id, PositionSkill.required_level >= 2,
        ).order_by(PositionSkill.id)).all()
        skill_id, required = requirements[0].skill_id, requirements[0].required_level
        db.execute(delete(EmployeeSkill).where(
            EmployeeSkill.employee_id == employee_id, EmployeeSkill.skill_id == skill_id,
        ))
        db.add(EmployeeSkill(
            employee_id=employee_id, skill_id=skill_id, proficiency_level=1,
            last_assessed_date=date(2020, 1, 1),
        ))

    issuer = "Çağrı Eğitim A.Ş."
    course = client.post(f"{BASE}/authoring/courses", headers=hr, json={
        "code": "DEMO-ASSESSMENT", "title": "Demo training with certificate",
        "skill_ids": [skill_id], "certificate_issuer": issuer,
    })
    assert course.status_code == 201, course.text
    course_id = course.json()["id"]
    publication = client.post(f"{BASE}/authoring/courses/{course_id}/decision", headers=hr, json={
        "revision": 1, "action": "PUBLISH",
    })
    assert publication.status_code == 200, publication.text

    gaps = f"{BASE}/employees/{employee_id}/skill-gaps"

    def skill_gap():
        response = client.get(gaps, headers=alex)
        assert response.status_code == 200, response.text
        return next(item for item in response.json()["requirements"] if item["skill"]["id"] == skill_id)

    before = skill_gap()
    assert before["gap"] == required - 1 and course_id in before["course_ids"]
    _, sarah_user = talent_demo.login("sarah.chen")
    assert client.get(f"{BASE}/employees/{sarah_user['employee_id']}/skill-gaps", headers=alex).status_code == 404
    exam = f"{BASE}/courses/{course_id}/assessment"
    questions = [{"prompt": "Choose the correct answer.", "options": ["First", "Second"], "correct_option": 0}]
    response = client.put(f"{exam}/editor", headers=hr, json={"passing_score": 100, "questions": questions})
    assert response.status_code == 200, response.text

    enrollments = f"{BASE}/employees/{employee_id}/enrollments"
    with ThreadPoolExecutor(max_workers=2) as executor:
        enrollment_responses = list(executor.map(
            lambda _: client.post(enrollments, headers=alex, json={"course_id": course_id}), range(2),
        ))
    assert sorted(item.status_code for item in enrollment_responses) == [201, 409]
    enrollment_id = next(item.json()["id"] for item in enrollment_responses if item.status_code == 201)
    assessment = f"{BASE}/enrollments/{enrollment_id}/assessment"
    review = f"{enrollments}/{enrollment_id}/completion-review"
    pdf_path = f"{enrollments}/{enrollment_id}/certificate"
    assert client.get(assessment, headers=alex).json() is None
    assert client.post(review, headers=sarah, json={"levels": []}).status_code == 409
    assert client.post(f"{exam}/publish", headers=hr, json={"version": 1, "revision": 1}).status_code == 200
    published = client.get(assessment, headers=alex).json()
    assert published["questions"] == [{"prompt": questions[0]["prompt"], "options": questions[0]["options"]}]
    assert client.get(assessment, headers=sarah).status_code == 404
    attempt = {"assessment_id": published["id"], "submission_id": str(uuid4()), "answers": [1]}
    failed = client.post(assessment, headers=alex, json=attempt)
    assert failed.status_code == 200 and not failed.json()["passed"], failed.text
    assert client.post(assessment, headers=alex, json=attempt).json()["id"] == failed.json()["id"]
    assert client.get(enrollments, headers=alex).json()[0]["status"] == "ENROLLED"

    attempt.update(submission_id=str(uuid4()), answers=[0])
    passed = client.post(assessment, headers=alex, json=attempt)
    assert passed.status_code == 200 and passed.json()["passed"], passed.text
    assert client.get(enrollments, headers=alex).json()[0]["status"] == "COMPLETED"
    results = client.get(f"{enrollments}/{enrollment_id}/assessment-results", headers=sarah).json()
    assert [item["passed"] for item in results] == [True, False]
    assert client.get(pdf_path, headers=alex).status_code == 404
    approval = {"levels": [{"skill_id": skill_id, "level": required}]}
    assert client.post(review, headers=alex, json=approval).status_code == 403
    with ThreadPoolExecutor(max_workers=2) as executor:
        approvals = list(executor.map(lambda headers: client.post(review, headers=headers, json=approval), [sarah, hr]))
    assert all(item.status_code == 200 for item in approvals), [item.text for item in approvals]
    first, second = (item.json()["certificate"]["reference"] for item in approvals)
    assert first == second
    assert skill_gap()["gap"] == 0
    with talent_demo.sessions() as db:
        assert db.scalar(select(func.count()).select_from(EmployeeSkill).where(
            EmployeeSkill.employee_id == employee_id, EmployeeSkill.skill_id == skill_id,
        )) == 2

    assert client.get(pdf_path).status_code == 401
    pdf = client.get(pdf_path, headers=alex)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    certificate = PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
    assert all(value in certificate for value in [issuer, first, "Alex Rivera", "Demo training with certificate"])
