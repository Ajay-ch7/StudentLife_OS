"""Creates the user a request runs as: one local user, or one sandbox per demo visitor."""
import threading
from datetime import timedelta

from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.types import utcnow
from app.models.application import Application
from app.models.job_dsa_plan import JobDSAPlanProblem
from app.models.student_profile import User

LOCAL_USER_EMAIL = "student@localhost"
DEMO_EMAIL_DOMAIN = "@demo.invalid"
DEMO_LIFETIME = timedelta(hours=24)
MAX_DEMO_USERS = 200

_demo_lock = threading.Lock()


def ensure_local_user(db: Session) -> User:
    """Return the workspace owner, creating an empty one on first run so onboarding can start."""
    user = db.query(User).order_by(User.id.asc()).first()
    if user is None:
        user = User(email=LOCAL_USER_EMAIL, full_name="Student")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_or_create_demo_user(db: Session, session_id: str) -> User:
    """Return the visitor's private demo workspace, seeding it on their first request."""
    from app.db.demo_data import seed_demo_workspace

    email = f"{session_id}{DEMO_EMAIL_DOMAIN}"
    # The UI opens with several parallel requests; the lock lets only one of them seed.
    with _demo_lock:
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            _prune_demo_users(db)
            user = User(email=email, full_name="Demo Student")
            db.add(user)
            db.commit()
            try:
                seed_demo_workspace(db, user)
            except Exception:
                # Never leave a half-filled workspace behind; the next request starts over.
                db.rollback()
                delete_users(db, [user.id])
                raise
            db.refresh(user)
    return user


def reset_demo_user(db: Session, user: User) -> None:
    """Replace a visitor's workspace with fresh sample data, keeping their Telegram connection."""
    email, chat_id = user.email, user.telegram_chat_id
    delete_users(db, [user.id])
    fresh = get_or_create_demo_user(db, email.removesuffix(DEMO_EMAIL_DOMAIN))
    fresh.telegram_chat_id = chat_id
    db.commit()


def _prune_demo_users(db: Session) -> None:
    demo_users = db.query(User).filter(User.email.endswith(DEMO_EMAIL_DOMAIN)).order_by(User.created_at.desc()).all()
    cutoff = utcnow() - DEMO_LIFETIME
    expired = [user.id for index, user in enumerate(demo_users) if index >= MAX_DEMO_USERS - 1 or user.created_at < cutoff]
    if expired:
        delete_users(db, expired)


def delete_users(db: Session, user_ids: list[int]) -> None:
    """Delete users and every row they own."""
    application_ids = [row.id for row in db.query(Application.id).filter(Application.user_id.in_(user_ids))]
    db.query(JobDSAPlanProblem).filter(JobDSAPlanProblem.application_id.in_(application_ids)).delete()
    for table in reversed(Base.metadata.sorted_tables):
        if "user_id" in table.c:
            db.execute(table.delete().where(table.c.user_id.in_(user_ids)))
    db.query(User).filter(User.id.in_(user_ids)).delete()
    db.commit()
