from datetime import date

from sqlalchemy import select

from app.modules.core_hr.models import Employee, Position
from app.modules.talent.models import EmployeeSkill, PerformanceReview, PositionSkill, TrainingCourseSkill


CAREER = "/api/v1/talent/career"


def test_nine_box_respects_period_bands_and_review_scope(talent_demo):
    client = talent_demo.client
    alex, alex_user = talent_demo.login("alex.rivera")
    sarah, sarah_user = talent_demo.login("sarah.chen")
    hr, hr_user = talent_demo.login("marcus.vance")
    alex_id, sarah_id, hr_id = (user["employee_id"] for user in (alex_user, sarah_user, hr_user))
    period = "2030-H1"
    with talent_demo.sessions.begin() as db:
        reports = db.scalars(select(Employee).where(
            Employee.manager_id == sarah_id, Employee.status != "TERMINATED",
        )).all()
        active_report_count = len(reports)
        other_report_id = next(item.id for item in reports if item.id != alex_id)
        hr_department = db.get(Employee, hr_id).department_id
        db.add_all([
            PerformanceReview(employee_id=alex_id, review_period=period, performance_score=4, potential_score=2.5),
            PerformanceReview(employee_id=other_report_id, review_period=period, performance_score=2.49, potential_score=3.99),
            PerformanceReview(employee_id=sarah_id, review_period=period, performance_score=4, potential_score=2.5),
            PerformanceReview(employee_id=hr_id, review_period=period, performance_score=4, potential_score=2.5),
        ])

    path = f"{CAREER}/9-box"
    assert client.get(path, headers=alex, params={"period": period}).status_code == 403
    assert client.get(f"{path}/employees", headers=alex, params={"period": period}).status_code == 403
    assert client.get(path, headers=sarah, params={"period": period, "department_id": hr_department}).status_code == 403
    result = client.get(path, headers=sarah, params={"period": period})
    assert result.status_code == 200, result.text
    data = result.json()
    cells = {(cell["performance"], cell["potential"]): cell["count"] for cell in data["cells"]}
    assert len(cells) == 9 and cells["HIGH", "MEDIUM"] == cells["LOW", "MEDIUM"] == 1
    assert data["reviewed"] == 2 and data["unreviewed"] == active_report_count - 2

    params = {"period": period, "performance": "HIGH", "potential": "MEDIUM"}
    page = client.get(f"{path}/employees", headers=sarah, params=params).json()
    assert [row["employee_id"] for row in page["items"]] == [alex_id]
    filtered = client.get(f"{path}/employees", headers=hr, params={**params, "department_id": hr_department}).json()
    assert [row["employee_id"] for row in filtered["items"]] == [hr_id]
    first = client.get(f"{path}/employees", headers=hr, params={**params, "limit": 1}).json()
    second = client.get(f"{path}/employees", headers=hr, params={**params, "limit": 1, "offset": 1}).json()
    assert first["has_more"] and first["items"][0]["employee_id"] != second["items"][0]["employee_id"]
    assert client.get(path, headers=sarah, params={"period": "2030-H2"}).json()["reviewed"] == 0
    unreviewed = client.get(f"{path}/employees", headers=sarah, params={"period": period}).json()
    assert len(unreviewed["items"]) == data["unreviewed"]
    assert all(item["performance_score"] is None for item in unreviewed["items"])


def test_career_path_uses_current_position_and_latest_skill_measurement(talent_demo):
    client = talent_demo.client
    alex, alex_user = talent_demo.login("alex.rivera")
    sarah, _ = talent_demo.login("sarah.chen")
    hr, _ = talent_demo.login("marcus.vance")
    employee_id = alex_user["employee_id"]

    with talent_demo.sessions.begin() as db:
        current = db.get(Position, db.get(Employee, employee_id).position_id)
        target, required = db.execute(
            select(Position, PositionSkill)
            .join(PositionSkill, PositionSkill.position_id == Position.id)
            .join(TrainingCourseSkill, TrainingCourseSkill.skill_id == PositionSkill.skill_id)
            .where(
                Position.department_id == current.department_id,
                Position.id != current.id,
                PositionSkill.required_level >= 3,
            )
            .order_by(Position.id, PositionSkill.id)
            .limit(1)
        ).one()
        source_id, target_id, skill_id, target_level = current.id, target.id, required.skill_id, required.required_level
        db.add(EmployeeSkill(
            employee_id=employee_id, skill_id=skill_id, proficiency_level=1, last_assessed_date=date(2030, 1, 1),
        ))

    payload = {"source_position_id": source_id, "target_position_id": target_id, "description": "Practice the target skills."}
    assert client.post(f"{CAREER}/paths", headers=alex, json=payload).status_code == 403
    assert client.post(f"{CAREER}/paths", headers=hr, json={**payload, "target_position_id": source_id}).status_code == 422
    created = client.post(f"{CAREER}/paths", headers=hr, json=payload)
    assert created.status_code == 201, created.text
    assert client.post(f"{CAREER}/paths", headers=hr, json=payload).status_code == 409
    path_id = created.json()["id"]
    assert [item["id"] for item in client.get(f"{CAREER}/my-paths", headers=alex).json()["paths"]] == [path_id]
    target_requirements = f"{CAREER}/my-paths/{path_id}/requirements"
    assert client.get(target_requirements, headers=sarah).status_code == 404

    def target_skill():
        response = client.get(target_requirements, headers=alex)
        assert response.status_code == 200, response.text
        return next(item for item in response.json() if item["skill"]["id"] == skill_id)

    initial = target_skill()
    assert initial["gap"] == target_level - 1 and initial["course_ids"]
    with talent_demo.sessions.begin() as db:
        db.add(EmployeeSkill(
            employee_id=employee_id, skill_id=skill_id, proficiency_level=target_level, last_assessed_date=date(2030, 1, 2),
        ))
    updated = target_skill()
    assert updated["gap"] == 0 and not updated["course_ids"]
    with talent_demo.sessions.begin() as db:
        assert db.get(Employee, employee_id).position_id == source_id
        db.get(Position, target_id).is_active = False
    assert client.get(f"{CAREER}/my-paths", headers=alex).json()["paths"] == []
