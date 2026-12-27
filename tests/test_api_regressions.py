"""API-level tests, each covering a bug that once reached the running app."""
import json
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import SlidingWindow
from app.db.database import SessionLocal, init_db
from app.db.seed import DEMO_EMAIL_DOMAIN, delete_users
from app.main import app
from app.models.approval_request import ApprovalRequest
from app.models.student_profile import User

API = "/api/v1"


@pytest.fixture
def client():
    init_db()
    with SessionLocal() as db:
        delete_users(db, [row.id for row in db.query(User.id)])
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def demo(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_mode", True)
    client.headers["X-Demo-Session"] = str(uuid.uuid4())
    return client


def pending(client, action_type):
    return next(item for item in client.get(f"{API}/approvals").json() if item["action_type"] == action_type)


def test_fresh_install_starts_at_onboarding(client):
    response = client.get(f"{API}/profile")
    assert response.status_code == 200
    assert response.json()["profile"] is None

    saved = client.post(f"{API}/profile", json={"full_name": "New Student", "leetcode_username": "new-student"})
    assert saved.status_code in (200, 201)
    assert client.get(f"{API}/profile").json()["profile"]["leetcode_username"] == "new-student"


def test_times_keep_their_instant(client):
    created = client.post(
        f"{API}/calendar/events",
        json={"title": "Lecture", "starts_at": "2027-03-01T10:00:00+05:30", "ends_at": "2027-03-01T11:00:00+05:30"},
    ).json()
    stored = datetime.fromisoformat(created["starts_at"])
    assert stored == datetime(2027, 3, 1, 4, 30, tzinfo=timezone.utc)
    assert stored.tzinfo is not None


def test_tool_caller_cannot_approve_its_own_request(client):
    response = client.post(
        f"{API}/tools/run",
        json={"tool_name": "send_telegram_message", "parameters": {"text": "hi"}, "approved": True},
    )
    assert response.json()["status"] == "approval_required"

    request = pending(client, "send_telegram_message")
    approved = client.put(f"{API}/approvals/{request['id']}/approve", json={}).json()
    assert json.loads(approved["result_json"])["status"] == "success"


def test_each_visitor_gets_an_isolated_workspace(demo):
    first = demo.get(f"{API}/tasks").json()
    assert first
    other = {"X-Demo-Session": str(uuid.uuid4())}
    second = demo.get(f"{API}/tasks", headers=other).json()
    assert {task["id"] for task in first}.isdisjoint(task["id"] for task in second)

    assert demo.put(f"{API}/tasks/{first[0]['id']}", json={"title": "Hijacked"}, headers=other).status_code == 404
    approval = pending(demo, "send_email_draft")
    assert demo.put(f"{API}/approvals/{approval['id']}/approve", json={}, headers=other).status_code == 404


def test_expired_demo_workspaces_are_deleted(demo):
    seeded = len(demo.get(f"{API}/approvals").json())
    with SessionLocal() as db:
        old = db.query(User).filter(User.email.endswith(DEMO_EMAIL_DOMAIN)).one()
        old.created_at = datetime.now(timezone.utc) - timedelta(days=2)
        db.commit()
    demo.get(f"{API}/profile", headers={"X-Demo-Session": str(uuid.uuid4())})
    with SessionLocal() as db:
        # Only the new visitor's rows remain.
        assert db.query(ApprovalRequest).count() == seeded
        assert db.query(User).filter(User.email.endswith(DEMO_EMAIL_DOMAIN)).count() == 1


def test_approving_a_draft_sends_it_once(demo):
    draft = pending(demo, "send_email_draft")
    approved = demo.put(f"{API}/approvals/{draft['id']}/approve", json={}).json()
    result = json.loads(approved["result_json"])
    assert result["status"] == "success"
    assert result["result"]["mocked"] is True
    assert demo.put(f"{API}/approvals/{draft['id']}/approve", json={}).status_code in (400, 409)


def test_interview_moves_a_clashing_study_block_after_approval(demo):
    study = next(event for event in demo.get(f"{API}/calendar").json() if event["title"].startswith("Deep Work"))
    result = demo.post(
        f"{API}/orchestrate",
        json={
            "event_type": "calendar_conflict",
            "payload": {"title": "Interview: Example Pay", "starts_at": study["starts_at"], "ends_at": study["ends_at"]},
        },
    ).json()
    assert result["status"] == "pending_approval"

    def events():
        return {event["title"]: event for event in demo.get(f"{API}/calendar").json()}

    assert "Interview: Example Pay" not in events()
    description = next(a for a in demo.get(f"{API}/approvals").json() if a["id"] == result["approval_id"])["description"]
    demo.put(f"{API}/approvals/{result['approval_id']}/approve", json={})
    after = events()
    assert after["Interview: Example Pay"]["starts_at"] == study["starts_at"]
    moved = after[study["title"]]
    assert moved["starts_at"] != study["starts_at"]
    assert moved["event_type"] == "study"
    # The plan shows, and picks, times in the student's own timezone.
    local = datetime.fromisoformat(moved["starts_at"]).astimezone(ZoneInfo("Asia/Kolkata"))
    assert 9 <= local.hour < 21
    assert f"{local:%a %b %d at %I:%M %p}" in description


@pytest.mark.parametrize(
    "path",
    [
        "/tasks", "/calendar", "/deadlines", "/activity", "/approvals", "/notifications",
        "/academic/assignments", "/academic/exams", "/academic/study-sessions", "/academic/study-plans",
        "/academic/materials", "/academic/courses", "/academic/projects", "/opportunities", "/applications",
        "/dsa", "/dsa/recommendations", "/dsa/job-applications", "/dsa/leetcode/status", "/dsa/roles",
        "/dsa/readiness/Software%20Engineer", "/jobs/pipeline", "/jobs/activity", "/tools/schema",
        "/agent/context", "/agent/history", "/orchestrate/history", "/config", "/health",
    ],
)
def test_read_endpoints_work_with_data(demo, path):
    response = demo.get(API + path)
    assert response.status_code == 200, response.text


def test_bad_job_input_is_a_client_error(client):
    assert client.post(f"{API}/jobs/pipeline/process", json={"job_text": "x"}).status_code == 422
    assert client.put(f"{API}/jobs/pipeline/9999/sop", json={"sop_draft": "text"}).status_code == 404
    assert client.post(f"{API}/jobs/pipeline/9999/regenerate-sop", json={}).status_code == 404


def test_inbox_works_without_an_ai_key(client):
    response = client.post(f"{API}/inbox/process", json={"content": "Physics lab report due Friday 5pm", "source_type": "email"})
    assert response.status_code == 200
    assert response.json()["tasks_created"][0]["title"] == "Physics lab report"


def test_demo_limits_ai_requests(demo, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_requests_per_10_min", 1)
    monkeypatch.setattr("app.core.rate_limit._per_client", SlidingWindow())
    statuses = [
        demo.post(f"{API}/inbox/preview", json={"content": f"Essay {n} due Friday", "source_type": "email"}).status_code
        for n in range(2)
    ]
    assert statuses == [200, 429]


def test_oversized_upload_is_rejected(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 10)
    response = client.post(f"{API}/academic/materials/upload", files={"file": ("notes.txt", b"x" * 11, "text/plain")})
    assert response.status_code == 413


DEMO_LISTS = [
    "tasks", "calendar", "deadlines", "activity", "approvals", "notifications", "academic/assignments", "academic/exams",
    "academic/study-sessions", "academic/study-plans", "academic/materials", "academic/courses", "academic/projects",
    "opportunities", "applications", "dsa/job-applications", "jobs/pipeline", "jobs/activity", "inbox/emails",
    "agent/history", "orchestrate/history",
]


def test_demo_has_something_to_show_everywhere(demo):
    empty = [path for path in DEMO_LISTS if not demo.get(f"{API}/{path}").json()]
    assert empty == []
    events = demo.get(f"{API}/calendar").json()
    starts = [datetime.fromisoformat(event["starts_at"]) for event in events]
    assert min(starts) < datetime.now(timezone.utc) - timedelta(days=7)
    assert max(starts) > datetime.now(timezone.utc) + timedelta(days=14)


def test_reset_demo_restores_the_sample_data(demo):
    before = len(demo.get(f"{API}/tasks").json())
    demo.post(f"{API}/tasks", json={"title": "Temporary"})
    with SessionLocal() as db:
        db.query(User).one().telegram_chat_id = "77"
        db.commit()
    assert demo.post(f"{API}/profile/reset-demo").status_code == 204
    tasks = demo.get(f"{API}/tasks").json()
    assert len(tasks) == before
    assert "Temporary" not in {task["title"] for task in tasks}
    with SessionLocal() as db:
        assert db.query(User).one().telegram_chat_id == "77"


def test_reset_is_refused_outside_demo_mode(client):
    client.post(f"{API}/profile", json={"full_name": "Real Student"})
    assert client.post(f"{API}/profile/reset-demo").status_code == 404
    assert client.get(f"{API}/profile").json()["profile"] is not None
