from concurrent.futures import ThreadPoolExecutor
from datetime import date

from sqlalchemy import select

from app.modules.core_hr.models import Employee
from app.modules.talent.models import EmployeeSkill, PositionSkill


def test_critical_position_succession_matches_skills_and_limits_access(talent_demo):
    client = talent_demo.client
    alex, alex_user = talent_demo.login("alex.rivera")
    sarah, sarah_user = talent_demo.login("sarah.chen")
    hr, _ = talent_demo.login("marcus.vance")
    alex_id, sarah_id = alex_user["employee_id"], sarah_user["employee_id"]
    base = "/api/v1/talent/career/succession/positions"
    assert client.get(base, headers=alex).status_code == 403
    positions = client.get(base, headers=hr).json()
    vp = next(item for item in positions if item["title"] == "VP of Engineering")
    outside = next(item for item in positions if item["department"] != vp["department"])
    visible = client.get(base, headers=sarah).json()
    assert vp in visible and all(pos["department"] == vp["department"] for pos in visible)
    plan_path = f"{base}/{vp['id']}"
    suggestion_path = f"{plan_path}/eligible-employees"
    assert client.get(f"{base}/{outside['id']}", headers=sarah).status_code == 404
    assert client.get(suggestion_path, headers=sarah).status_code == 403
    assert client.put(plan_path, headers=sarah).status_code == 403

    with talent_demo.sessions() as db:
        original_position = db.get(Employee, alex_id).position_id
        requirements = db.scalars(select(PositionSkill).where(PositionSkill.position_id == vp["id"])).all()
        assert requirements
        skill_id = requirements[0].skill_id
        requirement_count = len({item.skill_id for item in requirements})
        db.add(EmployeeSkill(employee_id=alex_id, skill_id=skill_id, proficiency_level=1, last_assessed_date=date(2030, 1, 1)))
        db.commit()
    initial = client.get(suggestion_path, headers=hr, params={"search": "Alex Rivera"})
    assert initial.status_code == 200, initial.text
    before = initial.json()["items"][0]
    assert before["employee_id"] == alex_id and before["required"] == requirement_count
    with talent_demo.sessions() as db:
        db.add(EmployeeSkill(employee_id=alex_id, skill_id=skill_id, proficiency_level=5, last_assessed_date=date(2030, 1, 2)))
        db.commit()
    after = client.get(suggestion_path, headers=hr, params={"search": "Alex Rivera"}).json()["items"][0]
    assert after["matched"] == before["matched"] + 1
    first_page = client.get(suggestion_path, headers=hr, params={"limit": 1}).json()
    second_page = client.get(suggestion_path, headers=hr, params={"limit": 1, "offset": 1}).json()
    assert first_page["has_more"] and first_page["items"][0]["employee_id"] != second_page["items"][0]["employee_id"]

    plan = client.put(plan_path, headers=hr)
    assert plan.status_code == 200 and plan.json()["position"]["has_plan"], plan.text
    payload = {"employee_id": alex_id, "priority": 1, "readiness": "DEVELOPING", "notes": "Lead a cross-team project."}
    with ThreadPoolExecutor(max_workers=2) as executor:
        replies = list(executor.map(lambda _: client.post(f"{plan_path}/candidates", headers=hr, json=payload), range(2)))
    assert sorted(reply.status_code for reply in replies) == [201, 409], [r.text for r in replies]
    assert client.post(f"{plan_path}/candidates", headers=hr, json={**payload, "employee_id": sarah_id}).status_code == 409
    assert client.get(suggestion_path, headers=hr, params={"search": "Alex Rivera"}).json()["items"] == []
    saved = client.put(f"{plan_path}/candidates/{alex_id}", headers=hr, json={**payload, "readiness": "READY_NOW"})
    assert saved.status_code == 200, saved.text
    assert client.get(plan_path, headers=sarah).json()["candidates"][0]["readiness"] == "READY_NOW"
    assert client.get(plan_path, headers=alex).status_code == 403
    with talent_demo.sessions() as db:
        employee = db.get(Employee, alex_id)
        assert employee.position_id == original_position
        employee.status = "TERMINATED"
        db.commit()
    assert not client.get(plan_path, headers=hr).json()["candidates"][0]["eligible"]
    assert client.delete(f"{plan_path}/candidates/{alex_id}", headers=sarah).status_code == 403
    removed = client.delete(f"{plan_path}/candidates/{alex_id}", headers=hr)
    assert removed.status_code == 200 and removed.json()["candidates"] == [], removed.text