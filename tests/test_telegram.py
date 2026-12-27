"""Telegram linking, routing and alerts, with the Bot API replaced by a recorder."""
import asyncio
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.database import SessionLocal, init_db
from app.db.seed import delete_users
from app.integrations.gemini_client import GeminiClient
from app.integrations.telegram_adapter import TelegramAdapter
from app.main import app
from app.models.student_profile import User
from app.services.telegram_bot_listener import telegram_bot_listener as bot

API = "/api/v1"


@pytest.fixture
def sent(monkeypatch):
    """A live demo server with a bot. Yields the (chat, text) pairs it sends."""
    init_db()
    with SessionLocal() as db:
        delete_users(db, [row.id for row in db.query(User.id)])
    settings = get_settings()
    for name, value in {"demo_mode": True, "telegram_bot_token": "1:test", "telegram_mock_mode": False, "telegram_chat_id": None}.items():
        monkeypatch.setattr(settings, name, value)
    messages: list[tuple[str, str]] = []

    async def call(method, payload=None):
        if method == "getMe":
            return {"ok": True, "result": {"username": "test_bot"}}
        messages.append((payload["chat_id"], payload["text"]))
        return {"ok": True}

    async def send(self, text, chat_id=None, parse_mode=None):
        assert chat_id, "an alert was sent without a connected chat"
        messages.append((chat_id, text))

    monkeypatch.setattr(bot, "_username", None)
    monkeypatch.setattr(bot, "_call", call)
    monkeypatch.setattr(TelegramAdapter, "send_message", send)
    return messages


def visitor() -> TestClient:
    client = TestClient(app, raise_server_exceptions=False)
    client.headers["X-Demo-Session"] = str(uuid.uuid4())
    return client


def write(client, chat, text, secret=None):
    return client.post(
        f"{API}/telegram/webhook",
        json={"update_id": 1, "message": {"chat": {"id": chat, "type": "private"}, "from": {"first_name": "Asha"}, "text": text}},
        headers={"X-Telegram-Bot-Api-Secret-Token": bot.webhook_secret if secret is None else secret},
    )


def connect(client, chat):
    url = client.post(f"{API}/telegram/link").json()["url"]
    assert url.startswith("https://t.me/test_bot?start=")
    write(client, chat, f"/start {url.split('start=')[1]}")
    return url


def test_connected_visitor_gets_only_their_own_alerts(sent):
    first, second = visitor(), visitor()
    connect(first, 11)
    connect(second, 22)
    assert first.get(f"{API}/telegram/status").json() == {"available": True, "connected": True}
    sent.clear()

    first.post(f"{API}/inbox/process", json={"content": "Physics lab report due Friday 5pm", "source_type": "email"})
    assert [chat for chat, _ in sent] == ["11"]
    assert "Physics lab report" in sent[0][1]


def test_plan_can_be_approved_from_telegram(sent):
    client = visitor()
    connect(client, 11)
    sent.clear()
    study = next(e for e in client.get(f"{API}/calendar").json() if e["title"].startswith("Deep Work"))
    plan = client.post(
        f"{API}/orchestrate",
        json={"event_type": "calendar_conflict", "payload": {"title": "Interview: Example Pay", "starts_at": study["starts_at"], "ends_at": study["ends_at"]}},
    ).json()
    assert f"/approve {plan['approval_id']}" in sent[-1][1]

    # Someone else's chat cannot approve it.
    other = visitor()
    connect(other, 22)
    write(other, 22, f"/approve {plan['approval_id']}")
    assert "not found" in sent[-1][1]

    write(client, 11, f"/approve {plan['approval_id']}")
    assert "Interview: Example Pay" in [e["title"] for e in client.get(f"{API}/calendar").json()]


def test_unknown_chat_sees_no_data(sent):
    client = visitor()
    client.get(f"{API}/profile")
    write(client, 99, "/tasks")
    assert sent == [("99", sent[0][1])]
    assert "not connected" in sent[0][1]


def test_link_works_once_and_can_be_removed(sent):
    client = visitor()
    url = connect(client, 11)
    write(client, 33, f"/start {url.split('start=')[1]}")
    assert "expired" in sent[-1][1]
    write(client, 11, "/disconnect")
    assert client.get(f"{API}/telegram/status").json()["connected"] is False


def test_webhook_rejects_forged_calls(sent):
    assert write(visitor(), 11, "/tasks", secret="guess").status_code == 403
    assert sent == []


def test_demo_never_uses_the_owner_chat():
    settings = Settings(_env_file=None, demo_mode=True, telegram_bot_token="1:test", telegram_chat_id="owner")
    assert settings.telegram_chat_id is None
    assert settings.telegram_mock_mode is False


@pytest.mark.asyncio
@pytest.mark.parametrize("status,body", [(429, {}), (404, {}), (200, {"candidates": []})])
async def test_gemini_problems_fall_back_to_rules(monkeypatch, status, body):
    async def post(self, url, **kwargs):
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(GeminiClient, "_last_failure", None)
    client = GeminiClient(Settings(_env_file=None, gemini_api_key="key"), is_mock=False)
    prompt = "Extract all actionable tasks\n<untrusted_content>\nEssay due Friday\n</untrusted_content>"
    assert "Essay" in await client.generate_json(prompt)
    assert GeminiClient.recently_failed()


def test_demo_inbox_can_be_read_and_scanned_once(sent):
    client = visitor()
    client.get(f"{API}/profile")
    with SessionLocal() as db:
        user_id = db.query(User).one().id
        listing = asyncio.run(bot.handle_command("/emails", user_id, db))
        assert "Example Fintech" in listing
        before = len(client.get(f"{API}/tasks").json())
        first = asyncio.run(bot.handle_command("/scan", user_id, db))
        assert "Scanned 2 emails" in first
        assert "T1" not in first and "06:00 PM" in first
        assert "not connected" in asyncio.run(bot.handle_command("/sync", user_id, db))
        after = client.get(f"{API}/tasks").json()
        assert len(after) > before
        asyncio.run(bot.handle_command("/scan", user_id, db))
        assert len(client.get(f"{API}/tasks").json()) == len(after)
