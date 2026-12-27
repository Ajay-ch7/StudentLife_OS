import re

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.seed import ensure_local_user, get_or_create_demo_user
from app.models.student_profile import User

_SESSION_ID = re.compile(r"[A-Za-z0-9-]{16,64}")


def get_current_user(
    x_demo_session: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not get_settings().demo_mode:
        return ensure_local_user(db)
    valid = x_demo_session and _SESSION_ID.fullmatch(x_demo_session)
    return get_or_create_demo_user(db, x_demo_session if valid else "shared")


def get_current_user_id(user: User = Depends(get_current_user)) -> int:
    return user.id
