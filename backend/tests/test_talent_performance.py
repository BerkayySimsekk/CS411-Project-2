"""Talent goals, reviews, and 360 feedback demo scenarios."""


def test_goals_reviews_and_feedback_permissions(talent_demo_module):
    client = talent_demo_module.client
    admin_headers, marcus = talent_demo_module.login("marcus.vance@enterprise-hrm.local")
    manager_headers, sarah = talent_demo_module.login("sarah.chen@enterprise-hrm.local")
    employee_headers, alex = talent_demo_module.login("alex.rivera@enterprise-hrm.local")
    period = "2026-H1"

    alex_goal = client.post(
        "/api/v1/talent/performance/goals",
        headers=employee_headers,
        json={
            "review_period": period,
            "title": "Ship reliability work",
            "target_text": "Close two high-priority incidents",
            "progress_pct": 20,
        },
    )
    assert alex_goal.status_code == 201, alex_goal.text
    goal_id = alex_goal.json()["items"][0]["id"]

    assert client.post(
        "/api/v1/talent/performance/goals",
        headers=employee_headers,
        json={
            "review_period": period,
            "audience": "EMPLOYEE",
            "employee_id": sarah["employee_id"],
            "title": "Not allowed",
            "target_text": "Nope",
        },
    ).status_code == 403

    progressed = client.patch(
        f"/api/v1/talent/performance/goals/{goal_id}",
        headers=employee_headers,
        json={"progress_pct": 55},
    )
    assert progressed.status_code == 200, progressed.text
    assert progressed.json()["progress_pct"] == 55

    team_goals = client.get(
        f"/api/v1/talent/performance/goals?review_period={period}&employee_id={alex['employee_id']}",
        headers=manager_headers,
    )
    assert team_goals.status_code == 200, team_goals.text
    assert any(item["id"] == goal_id for item in team_goals.json()["items"])

    assert client.get(
        f"/api/v1/talent/performance/goals?review_period={period}&employee_id={marcus['employee_id']}",
        headers=manager_headers,
    ).status_code == 403

    reviews = client.get(
        f"/api/v1/talent/performance/reviews?review_period={period}&employee_id={alex['employee_id']}",
        headers=manager_headers,
    )
    assert reviews.status_code == 200, reviews.text
    assert reviews.json()["total"] == 1
    review_id = reviews.json()["items"][0]["id"]
    updated = client.patch(
        f"/api/v1/talent/performance/reviews/{review_id}",
        headers=manager_headers,
        json={"performance_score": 4.2, "potential_score": 4.5, "summary": "Strong delivery"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["performance_score"] == 4.2
    assert updated.json()["okr_completion_pct"] == 55.0

    manager_for_alex = client.post(
        "/api/v1/talent/performance/goals",
        headers=manager_headers,
        json={
            "review_period": period,
            "audience": "EMPLOYEE",
            "employee_id": alex["employee_id"],
            "title": "Manager-set reliability",
            "target_text": "Ship the incident playbook",
        },
    )
    assert manager_for_alex.status_code == 201, manager_for_alex.text
    assert manager_for_alex.json()["total"] == 1
    assert manager_for_alex.json()["items"][0]["employee_id"] == alex["employee_id"]

    team_goal = client.post(
        "/api/v1/talent/performance/goals",
        headers=manager_headers,
        json={
            "review_period": period,
            "audience": "TEAM",
            "title": "Team uptime",
            "target_text": "Keep P1 under control",
            "metric_label": "P1 closed",
            "metric_target": 3,
            "metric_current": 0,
        },
    )
    assert team_goal.status_code == 201, team_goal.text
    assert team_goal.json()["total"] >= 1
    assert all(item["scope"] == "TEAM" for item in team_goal.json()["items"])
    assert all(item["shared_group_id"] for item in team_goal.json()["items"])

    team_goal_id = team_goal.json()["items"][0]["id"]
    team_context = client.get(
        f"/api/v1/talent/performance/goals/{team_goal_id}/context",
        headers=manager_headers,
    )
    assert team_context.status_code == 200, team_context.text
    assert len(team_context.json()["assignees"]) >= 1
    alex_assignee = next(
        item
        for item in team_context.json()["assignees"]
        if item["employee_id"] == alex["employee_id"]
    )
    assert alex_assignee["review"] is not None
    assert alex_assignee["review"]["performance_score"] == 4.2

    company_goal = client.post(
        "/api/v1/talent/performance/goals",
        headers=admin_headers,
        json={
            "review_period": period,
            "audience": "EVERYONE",
            "title": "Company safety training",
            "target_text": "Complete the annual module",
        },
    )
    assert company_goal.status_code == 201, company_goal.text
    assert company_goal.json()["total"] >= 3
    assert all(item["scope"] == "COMPANY" for item in company_goal.json()["items"])

    assert client.post(
        "/api/v1/talent/performance/reviews",
        headers=manager_headers,
        json={
            "employee_id": alex["employee_id"],
            "review_period": period,
            "performance_score": 3,
            "potential_score": 3,
        },
    ).status_code == 409

    assert client.post(
        "/api/v1/talent/performance/reviews",
        headers=employee_headers,
        json={
            "employee_id": alex["employee_id"],
            "review_period": "2026-H2",
            "performance_score": 3,
            "potential_score": 3,
        },
    ).status_code == 403

    feedback = client.post(
        "/api/v1/talent/performance/feedback-360",
        headers=manager_headers,
        json={
            "subject_employee_id": alex["employee_id"],
            "review_period": period,
            "relationship": "MANAGER",
            "score": 4.5,
            "comment": "Reliable teammate",
        },
    )
    assert feedback.status_code == 201, feedback.text

    assert client.post(
        "/api/v1/talent/performance/feedback-360",
        headers=manager_headers,
        json={
            "subject_employee_id": alex["employee_id"],
            "review_period": period,
            "relationship": "MANAGER",
            "score": 4,
        },
    ).status_code == 409

    assert client.post(
        "/api/v1/talent/performance/feedback-360",
        headers=employee_headers,
        json={
            "subject_employee_id": alex["employee_id"],
            "review_period": period,
            "relationship": "PEER",
            "score": 4,
        },
    ).status_code == 403

    alex_view = client.get(
        f"/api/v1/talent/performance/feedback-360?review_period={period}&subject_employee_id={alex['employee_id']}",
        headers=employee_headers,
    )
    assert alex_view.status_code == 200
    assert alex_view.json()["total"] >= 1

    h2 = client.post(
        "/api/v1/talent/performance/reviews",
        headers=admin_headers,
        json={
            "employee_id": sarah["employee_id"],
            "review_period": "2026-H2",
            "performance_score": 4.1,
            "potential_score": 4.0,
            "summary": "Steady leadership",
        },
    )
    assert h2.status_code == 201, h2.text
    assert h2.json()["review_period"] == "2026-H2"
