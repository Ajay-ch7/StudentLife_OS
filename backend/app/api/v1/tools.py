import json

from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user_id
from app.db.database import get_db
from app.models.calendar_event import CalendarEvent
from app.schemas.tools import RescheduleEventInput, ToolDefinition, ToolRunRequest, ToolRunResponse
from app.services.approval_service import ApprovalService
from app.services.student_time import format_local
from app.tools.tool_registry import tool_registry

router = APIRouter(prefix="/tools", tags=["tools"])


def _describe_request(db: Session, user_id: int, payload: ToolRunRequest) -> str:
    """Tell the student what they are approving, in plain words."""
    if payload.tool_name == "reschedule_event":
        request = RescheduleEventInput(**payload.parameters)
        event = db.query(CalendarEvent).filter(CalendarEvent.id == request.event_id, CalendarEvent.user_id == user_id).first()
        if event:
            reason = f"\nReason: {request.reason}" if request.reason else ""
            return f"Move '{event.title}' to {format_local(db, user_id, request.new_starts_at)}{reason}"
    details = "\n".join(f"{name}: {value}" for name, value in payload.parameters.items())
    return f"{payload.tool_name.replace('_', ' ').capitalize()}\n{details}".strip()


@router.get("/schema", response_model=list[ToolDefinition])
def get_tool_schemas() -> list[ToolDefinition]:
    """Return OpenAPI / JSON schema definitions for all registered agent tools."""
    return tool_registry.get_schemas()


@router.post("/run", response_model=ToolRunResponse)
async def run_tool(
    payload: ToolRunRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ToolRunResponse:
    """Execute a registered backend tool with safety checks, input validation, and audit logging."""
    response = await tool_registry.execute_tool(
        name=payload.tool_name,
        parameters=payload.parameters,
        user_id=user_id,
        db=db,
        workflow_id=payload.workflow_id,
    )
    if response.status == "approval_required":
        # Callers can only ask; a person approves through /approvals.
        try:
            description = _describe_request(db, user_id, payload)
        except ValidationError as exc:
            return ToolRunResponse(tool_name=payload.tool_name, status="error", error=f"Invalid parameters: {exc.errors(include_url=False)}")
        ApprovalService.create(
            db,
            user_id,
            payload.tool_name,
            description,
            json.dumps({"tool_name": payload.tool_name, "parameters": payload.parameters}, default=str),
        )
    return response
