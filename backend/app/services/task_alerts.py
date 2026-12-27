import logging
from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.integrations.telegram_adapter import TelegramAdapter
from app.services.student_time import format_local
from app.services.telegram_link import chat_id_for

logger = logging.getLogger(__name__)


async def alert_new_tasks(user_id: int, result: dict[str, Any]) -> None:
    """Tell the student on Telegram which tasks were just added. Runs after the response is sent."""
    with SessionLocal() as db:
        chat_id = chat_id_for(db, user_id)
        if not chat_id:
            return
        lines = ["📩 New tasks added:"]
        for task in result["tasks_created"]:
            due = task.get("deadline")
            due = datetime.fromisoformat(due) if isinstance(due, str) else due
            lines.append(f"• {task['title']}" + (f" (due {format_local(db, user_id, due)})" if due else ""))
        for clash in result["detected_conflicts"]:
            names = ", ".join(event["title"] for event in clash["conflicts"])
            lines.append(f"⚠️ {clash['task_title']} is due during: {names}")
    try:
        await TelegramAdapter(get_settings()).send_message("\n".join(lines), chat_id=chat_id)
    except Exception as exc:
        logger.warning("Could not send the task alert: %s", type(exc).__name__)
