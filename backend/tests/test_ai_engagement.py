import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import gettempdir
from urllib.error import URLError

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(gettempdir()) / 'hrm_test_phase0.db'}")

from app.core.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.ai_automation import ollama_client  # noqa: E402
from app.modules.ai_automation.models import PulseSurveyResponse  # noqa: E402
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402


SURVEYS = "/api/v1/ai/engagement/surveys"
KUDOS = "/api/v1/ai/engagement/kudos"
SURVEY = {"title": "Workplace pulse", "question": "How was your work experience this week?"}


@pytest.fixture(scope="module")
def client():
    seed_database(reset=True)
    return TestClient(app)


def _login(client, username):
    response = client.post("/api/v1/auth/login", json={
        "email": f"{username}@enterprise-hrm.local",
        "password": DEMO_PASSWORD,
    })
    assert response.status_code == 200
    payload = response.json()
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]["employee_id"]


def _publish(client, headers):
    response = client.post(SURVEYS, headers=headers, json=SURVEY)
    assert response.status_code == 201
    return response.json()["id"]


def test_only_one_response_and_hr_can_only_see_aggregates(client):
    hr, _ = _login(client, "marcus.vance")
    employee, _ = _login(client, "alex.rivera")
    survey_id = _publish(client, hr)
    survey_url = f"{SURVEYS}/{survey_id}"

    def submit(_):
        return client.post(f"{survey_url}/responses", headers=employee, json={"rating": 4, "comment": "Good teamwork."})

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = list(pool.map(submit, range(2)))
    assert sorted(response.status_code for response in attempts) == [201, 409]
    assert submit(None).status_code == 409
    ratings = client.get(f"{survey_url}/ratings", headers=hr)
    assert ratings.json() == {
        "response_count": 1,
        "distribution": [{"rating": score, "count": int(score == 4)} for score in range(1, 6)],
    }
    listed = next(survey for survey in client.get(SURVEYS, headers=employee).json() if survey["id"] == survey_id)
    assert listed["has_responded"] is True
    assert "comment" not in listed


def test_permissions_for_publication_reports_and_kudos(client):
    hr, hr_id = _login(client, "marcus.vance")
    employee, employee_id = _login(client, "alex.rivera")
    teammate, teammate_id = _login(client, "sarah.chen")
    survey_id = _publish(client, hr)
    assert client.post(SURVEYS, headers=employee, json=SURVEY).status_code == 403
    assert client.get(f"{SURVEYS}/{survey_id}/ratings", headers=teammate).status_code == 403
    assert client.post(f"{SURVEYS}/{survey_id}/analysis", headers=employee).status_code == 403
    assert client.get(SURVEYS).status_code == 401
    assert client.post(KUDOS, json={"recipient_employee_id": teammate_id, "message": "Thank you!"}).status_code == 401
    for invalid_recipient in (employee_id, hr_id):
        assert client.post(KUDOS, headers=employee, json={
            "recipient_employee_id": invalid_recipient, "message": "Thank you!",
        }).status_code == 403

    message = "Thanks for helping with the release!"
    sent = client.post(KUDOS, headers=employee, json={"recipient_employee_id": teammate_id, "message": message})
    assert sent.status_code == 201
    received = client.get(KUDOS, headers=teammate).json()["received"]
    assert any(item["id"] == sent.json()["id"] and item["sender_name"] == "Alex Rivera" and item["message"] == message for item in received)
    for other in (employee, hr):
        assert sent.json()["id"] not in {item["id"] for item in client.get(KUDOS, headers=other).json()["received"]}


def test_analysis_receives_only_redacted_comment_text(client, monkeypatch):
    hr, _ = _login(client, "marcus.vance")
    employee, employee_id = _login(client, "alex.rivera")
    survey_url = f"{SURVEYS}/{_publish(client, hr)}"
    comment = (
        "Alex Rivera worked with SARAH; improved collaboration. "
        f"Employee ID {employee_id}, EMP-0004, alex.rivera@enterprise-hrm.local."
    )
    assert client.post(f"{survey_url}/responses", headers=employee, json={"rating": 5, "comment": comment}).status_code == 201

    def analyze(messages, *, json_output):
        assert json_output
        payload = json.loads(messages[1]["content"])
        assert payload["comment_count"] == 1
        sent = payload["comments"]
        assert len(sent) == 1
        assert "improved collaboration" in sent[0]
        for identity in ("Alex", "Rivera", "SARAH", str(employee_id), "EMP-", "@"):
            assert identity not in sent[0]
        return json.dumps({
            "sentiment": "POSITIVE",
            "themes": ["Collaboration"],
            "summary": ["Feedback describes stronger collaboration."],
        })

    monkeypatch.setattr(ollama_client, "generate_reply", analyze)
    response = client.post(f"{survey_url}/analysis", headers=hr)
    assert response.status_code == 200, response.text
    assert response.json()["comment_count"] == 1
    assert response.json()["sentiment"] == "POSITIVE"
    assert response.json()["themes"] == ["Collaboration"]
    assert response.json()["summary"] == "Feedback describes stronger collaboration."


@pytest.mark.parametrize("model_summary", ["No comments were provided for analysis.", [], None])
def test_saved_comment_cannot_be_reported_as_missing(client, monkeypatch, model_summary):
    hr, _ = _login(client, "marcus.vance")
    employee, _ = _login(client, "alex.rivera")
    survey_id = _publish(client, hr)
    survey_url = f"{SURVEYS}/{survey_id}"
    response = client.post(
        f"{survey_url}/responses", headers=employee, json={"rating": 3, "comment": "qwert"}
    )
    assert response.status_code == 201

    def false_empty(messages, *, json_output):
        assert json.loads(messages[1]["content"]) == {"comment_count": 1, "comments": ["qwert"]}
        return json.dumps({
            "sentiment": "NEUTRAL", "themes": [], "summary": model_summary,
        })

    monkeypatch.setattr(ollama_client, "generate_reply", false_empty)
    analysis = client.post(f"{survey_url}/analysis", headers=hr)
    assert analysis.status_code == 200
    assert analysis.json()["comment_count"] == 1
    assert analysis.json()["sentiment"] is None
    assert "Comments were received" in analysis.json()["summary"]

    # Old rows can contain whitespace even though new responses require a comment.
    with SessionLocal.begin() as db:
        db.execute(update(PulseSurveyResponse).where(PulseSurveyResponse.survey_id == survey_id).values(comment=" \t "))
    empty = client.post(f"{survey_url}/analysis", headers=hr)
    assert empty.status_code == 200 and empty.json() is None
    assert client.get(f"{survey_url}/ratings", headers=hr).json()["response_count"] == 1


def test_ollama_connection_failure_only_disables_comment_analysis(client, monkeypatch):
    hr, _ = _login(client, "marcus.vance")
    employee, _ = _login(client, "alex.rivera")
    teammate, teammate_id = _login(client, "sarah.chen")
    survey_url = f"{SURVEYS}/{_publish(client, hr)}"
    calls = []

    def unavailable(*args, **kwargs):
        calls.append(True)
        raise URLError(ConnectionRefusedError())

    monkeypatch.setattr(ollama_client, "urlopen", unavailable)
    assert client.post(f"{survey_url}/analysis", headers=hr).json() is None
    assert client.post(f"{survey_url}/responses", headers=employee, json={"rating": 2, "comment": "Too many meetings."}).status_code == 201
    response = client.post(f"{survey_url}/analysis", headers=hr)
    assert response.status_code == 503
    assert "Ratings are still available" in response.json()["detail"]
    assert client.post(f"{survey_url}/responses", headers=teammate, json={"rating": 5, "comment": "Helpful team."}).status_code == 201
    assert client.post(KUDOS, headers=employee, json={"recipient_employee_id": teammate_id, "message": "Great work!"}).status_code == 201
    assert client.get(f"{survey_url}/ratings", headers=hr).json()["response_count"] == 2
    assert calls == [True]
