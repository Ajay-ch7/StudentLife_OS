"""The MCP connector that OpenClaw uses, running against the real API."""
import asyncio
import importlib.util
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import types

from app.core.config import get_settings
from app.db.database import SessionLocal, init_db
from app.db.seed import delete_users
from app.main import app
from app.models.student_profile import User

_spec = importlib.util.spec_from_file_location("studentlife_mcp", Path(__file__).parents[1] / "openclaw" / "studentlife_mcp.py")
connector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(connector)


@pytest.fixture
def api(monkeypatch):
    init_db()
    with SessionLocal() as db:
        delete_users(db, [row.id for row in db.query(User.id)])
    monkeypatch.setattr(get_settings(), "demo_mode", True)
    client = TestClient(app, headers={"X-Demo-Session": connector.WORKSPACE})

    async def call_api(method, path, **options):
        response = client.request(method, f"/api/v1{path}", **options)
        response.raise_for_status()
        return response.json()

    monkeypatch.setattr(connector, "call_api", call_api)
    return client


def call(name, **arguments):
    result = asyncio.run(connector.call_tool(None, types.CallToolRequestParams(name=name, arguments=arguments)))
    return result.content[0].text, bool(result.is_error)


def test_every_allowed_tool_exists_and_nothing_else_is_offered(api):
    names = {tool.name for tool in asyncio.run(connector.list_tools(None, None)).tools}
    assert names == connector.ALLOWED_TOOLS
    assert not any("approv" in name for name in names)
    assert call("send_email_draft", draft_id="1") == ("Unknown tool: send_email_draft", True)


def test_rescheduling_waits_for_the_student(api):
    event = next(item for item in api.get("/api/v1/calendar").json() if item["title"].startswith("Deep Work"))
    times = {"new_starts_at": "2027-03-01T10:00:00+05:30", "new_ends_at": "2027-03-01T11:00:00+05:30"}
    text, is_error = call("reschedule_event", event_id=event["id"], reason="Interview", **times)
    assert "only the student can approve" in text and not is_error

    def current():
        return next(item for item in api.get("/api/v1/calendar").json() if item["id"] == event["id"])

    assert current()["starts_at"] == event["starts_at"]
    request = next(item for item in api.get("/api/v1/approvals").json() if item["action_type"] == "reschedule_event")
    assert request["description"] == f"Move '{event['title']}' to Mon Mar 01 at 10:00 AM\nReason: Interview"
    assert api.put(f"/api/v1/approvals/{request['id']}/approve", json={}).status_code == 200
    assert current()["starts_at"] != event["starts_at"]


def test_bad_arguments_are_reported_without_filing_a_request(api):
    before = len(api.get("/api/v1/approvals").json())
    text, is_error = call("reschedule_event", event_id="soon")
    assert is_error and "Invalid parameters" in text
    assert len(api.get("/api/v1/approvals").json()) == before


def test_agent_is_told_when_the_app_is_off(monkeypatch):
    async def offline(*_args, **_options):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(connector, "call_api", offline)
    assert call("get_tasks") == (connector.OFFLINE, True)
