"""Times shown to the student, and "9 AM" style rules, use the timezone from their profile."""
from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.models.student_profile import StudentProfile


def student_timezone(db: Session, user_id: int) -> tzinfo:
    row = db.query(StudentProfile.timezone).filter(StudentProfile.user_id == user_id).first()
    try:
        return ZoneInfo(row[0]) if row and row[0] else timezone.utc
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc


def format_local(db: Session, user_id: int, value: datetime, pattern: str = "%a %b %d at %I:%M %p") -> str:
    value = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return value.astimezone(student_timezone(db, user_id)).strftime(pattern)
