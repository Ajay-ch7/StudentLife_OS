"""Connects a Telegram chat to one workspace, and finds the chat to alert for a user.

The website creates a one-time code and opens t.me/<bot>?start=<code>. Pressing Start in
Telegram sends the code back from the student's own chat, which proves they own both sides.
"""
import secrets

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.seed import ensure_local_user
from app.models.student_profile import User


def chat_id_for(db: Session, user_id: int, settings: Settings | None = None) -> str | None:
    """The only chat that may receive this user's alerts, or None if they have not connected one."""
    settings = settings or get_settings()
    row = db.query(User.telegram_chat_id).filter(User.id == user_id).first()
    if row and row[0]:
        return row[0]
    return None if settings.demo_mode else settings.telegram_chat_id


def create_link_code(db: Session, user: User) -> str:
    user.telegram_link_code = secrets.token_urlsafe(24)
    db.commit()
    return user.telegram_link_code


def redeem_link_code(db: Session, code: str, chat_id: str) -> User | None:
    user = db.query(User).filter(User.telegram_link_code == code).first() if code else None
    if user is None:
        return None
    # A chat follows one workspace at a time.
    db.query(User).filter(User.telegram_chat_id == chat_id).update({"telegram_chat_id": None})
    user.telegram_chat_id = chat_id
    user.telegram_link_code = None
    db.commit()
    return user


def disconnect(db: Session, user: User) -> None:
    user.telegram_chat_id = None
    user.telegram_link_code = None
    db.commit()


def user_for_chat(db: Session, chat_id: str) -> User | None:
    user = db.query(User).filter(User.telegram_chat_id == chat_id).first()
    settings = get_settings()
    if user is None and not settings.demo_mode and settings.telegram_chat_id == chat_id:
        return ensure_local_user(db)
    return user
