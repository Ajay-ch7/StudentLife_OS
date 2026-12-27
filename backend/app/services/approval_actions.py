"""Runs the action behind an approval once a human has approved it.

Shared by the REST API and the Telegram bot so both channels behave the same.
"""
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.approval_request import ApprovalRequest
from app.models.study_session import StudySession
from app.schemas.calendar import CalendarEventInput
from app.services.approval_service import ApprovalService
from app.services.scheduling_service import create_event


async def execute_approved_action(db: Session, user_id: int, request: ApprovalRequest) -> dict[str, Any] | None:
    """Execute an approved request and record the outcome. Returns None if it has no action attached."""
    metadata = json.loads(request.metadata_json) if request.metadata_json else {}
    try:
        result = await _dispatch(db, user_id, request, metadata)
    except ValueError as exc:
        db.rollback()
        result = {"status": "error", "error": str(exc)}
    if result is not None:
        ApprovalService.record_result(db, request, result)
    return result


async def _dispatch(db: Session, user_id: int, request: ApprovalRequest, metadata: dict[str, Any]) -> dict[str, Any] | None:
    from app.tools.tool_registry import tool_registry

    tool_name, parameters = metadata.get("tool_name"), metadata.get("parameters", {})
    if request.action_type == "send_email_draft" and metadata.get("draft_id"):
        tool_name, parameters = "send_email_draft", {"draft_id": metadata["draft_id"]}
    if tool_name:
        response = await tool_registry.execute_tool(
            name=tool_name, parameters=parameters, user_id=user_id, db=db, approved=True
        )
        outcome = response.model_dump()
        # A tool can run without raising and still report that the external call failed.
        if isinstance(response.result, dict) and response.result.get("status") == "failed":
            outcome.update(status="error", error=response.result.get("error"))
        return outcome

    if request.action_type == "orchestrated_plan":
        from app.services.orchestrator import multi_agent_orchestrator

        results = await multi_agent_orchestrator.execute_approved_plan(db, user_id, request)
        return {"status": "executed", "results": results}

    if request.action_type == "submit_application":
        application = (
            db.query(Application)
            .filter(Application.id == metadata.get("application_id"), Application.user_id == user_id)
            .first()
        )
        if application is None:
            raise ValueError("Application not found")
        application.status = "submitted"
        db.commit()
        return {"status": "submitted", "application_id": application.id}

    if request.action_type == "reschedule_missed_sessions":
        return _reschedule_sessions(db, user_id, metadata.get("session_ids", []))
    return None


def _reschedule_sessions(db: Session, user_id: int, session_ids: list[int]) -> dict[str, Any]:
    sessions = db.query(StudySession).filter(StudySession.user_id == user_id, StudySession.id.in_(session_ids)).all()
    event_ids = []
    start = datetime.now(timezone.utc) + timedelta(days=1)
    for session in sessions:
        end = start + (session.planned_end - session.planned_start)
        event = create_event(
            db,
            user_id,
            CalendarEventInput(
                title=f"Recovery: {session.topic}", starts_at=start, ends_at=end, event_type="study", task_id=session.task_id
            ),
        )
        session.planned_start, session.planned_end, session.status = start, end, "planned"
        event_ids.append(event.id)
        start = end + timedelta(minutes=15)
    db.commit()
    return {"status": "rescheduled", "replacement_event_ids": event_ids}
