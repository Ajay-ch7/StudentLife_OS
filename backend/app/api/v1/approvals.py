from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user_id
from app.db.database import get_db
from app.models.approval_request import ApprovalRequest
from app.schemas.approvals import ApprovalAction, ApprovalCreate
from app.schemas.common import ApprovalResponse
from app.services.approval_actions import execute_approved_action
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> list[ApprovalRequest]:
    requests = db.query(ApprovalRequest).filter(ApprovalRequest.user_id == user_id).order_by(ApprovalRequest.requested_at.desc()).all()
    return [ApprovalService.expire_if_needed(db, request) for request in requests]


@router.post("", response_model=ApprovalResponse)
def create_approval(payload: ApprovalCreate, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> ApprovalResponse:
    return ApprovalService.create(db, user_id, **payload.model_dump())


def _resolve(request_id: int, status: str, payload: ApprovalAction, user_id: int, db: Session) -> ApprovalRequest:
    request = db.query(ApprovalRequest).filter(ApprovalRequest.id == request_id, ApprovalRequest.user_id == user_id).first()
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    try:
        return ApprovalService.resolve(db, request, status, payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{request_id}/approve", response_model=ApprovalResponse)
async def approve(request_id: int, payload: ApprovalAction, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> ApprovalResponse:
    request = _resolve(request_id, "approved", payload, user_id, db)
    await execute_approved_action(db, user_id, request)
    return request


@router.put("/{request_id}/reject", response_model=ApprovalResponse)
def reject(request_id: int, payload: ApprovalAction, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> ApprovalResponse:
    return _resolve(request_id, "rejected", payload, user_id, db)


@router.put("/{request_id}/expire", response_model=ApprovalResponse)
def expire(request_id: int, payload: ApprovalAction, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> ApprovalResponse:
    return _resolve(request_id, "expired", payload, user_id, db)


@router.put("/{request_id}/retry", response_model=ApprovalResponse)
def retry(request_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)) -> ApprovalResponse:
    request = db.query(ApprovalRequest).filter(ApprovalRequest.id == request_id, ApprovalRequest.user_id == user_id).first()
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    try:
        return ApprovalService.retry(db, request)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
