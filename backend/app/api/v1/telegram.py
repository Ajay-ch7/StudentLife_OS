import hmac

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user
from app.db.database import get_db
from app.models.student_profile import User
from app.services.telegram_bot_listener import telegram_bot_listener
from app.services.telegram_link import chat_id_for, create_link_code, disconnect

router = APIRouter(prefix="/telegram", tags=["telegram"])


class TelegramStatus(BaseModel):
    available: bool
    connected: bool


@router.get("/status", response_model=TelegramStatus)
def telegram_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> TelegramStatus:
    available = telegram_bot_listener.is_configured
    return TelegramStatus(available=available, connected=available and chat_id_for(db, user.id) is not None)


@router.post("/link")
async def create_link(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    """Return a one-time link that connects the caller's Telegram chat to their workspace."""
    username = await telegram_bot_listener.get_username() if telegram_bot_listener.is_configured else None
    if not username:
        raise HTTPException(status_code=503, detail="The Telegram bot is not available right now")
    return {"url": f"https://t.me/{username}?start={create_link_code(db, user)}"}


@router.delete("/link", status_code=204)
def remove_link(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    disconnect(db, user)


@router.post("/webhook", include_in_schema=False)
async def receive_update(
    request: Request,
    tasks: BackgroundTasks,
    x_telegram_bot_api_secret_token: str = Header(default=""),
) -> dict[str, bool]:
    """Telegram calls this with each message. The secret header proves the caller is Telegram."""
    listener = telegram_bot_listener
    if not listener.is_configured or not hmac.compare_digest(
        x_telegram_bot_api_secret_token.encode(), listener.webhook_secret.encode()
    ):
        raise HTTPException(status_code=403, detail="Forbidden")
    # Answer at once: Telegram resends an update if the reply is slow.
    tasks.add_task(listener.process_update, await request.json())
    return {"ok": True}
