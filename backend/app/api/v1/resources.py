from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user_id
from app.db.database import get_db
from app.models.activity_log import ActivityLog
from app.models.deadline import Deadline
from app.schemas.common import (
    ActivityResponse,
    DeadlineResponse,
)

router = APIRouter(tags=["workspace"])


@router.get("/deadlines", response_model=list[DeadlineResponse])
def list_deadlines(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> list[Deadline]:
    return db.query(Deadline).filter(Deadline.user_id == user_id).order_by(Deadline.due_at.asc()).all()


@router.get("/activity", response_model=list[ActivityResponse])
def list_activity(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> list[ActivityLog]:
    return db.query(ActivityLog).filter(ActivityLog.user_id == user_id).order_by(ActivityLog.created_at.desc()).all()

