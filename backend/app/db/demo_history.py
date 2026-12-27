"""The second half of the demo workspace: emails, jobs and history a working account would have built up."""
import json
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.agent_action import AgentAction
from app.models.calendar_event import CalendarEvent
from app.models.email_message import EmailMessage
from app.models.job_pipeline import ActiveJobPipeline
from app.models.student_profile import User
from app.services.dsa_role_requirements import compute_role_readiness

# weekday: (title, start hour, start minute, length in minutes, location, type)
_TIMETABLE = {
    0: [("Database Systems Lecture", 10, 0, 90, "Auditorium Hall B", "class"), ("Operating Systems Lab", 14, 0, 90, "CS Lab 2", "lab")],
    1: [("Computer Networks Tutorial", 9, 0, 60, "Room 204", "class"), ("Algorithms Lecture", 11, 0, 90, "Room 101", "class")],
    2: [("Database Systems Lecture", 10, 0, 90, "Auditorium Hall B", "class"), ("Capstone Project Team Sync", 16, 0, 60, "Google Meet", "meeting")],
    3: [("Algorithms Lecture", 11, 0, 90, "Room 101", "class"), ("Computer Networks Lecture", 14, 0, 60, "Room 204", "class")],
    4: [("Operating Systems Lecture", 10, 0, 90, "Room 110", "class")],
}
# days from today: same fields
_ONE_OFF = {
    5: ("Mock Technical Interview", 17, 0, 60, "Career Center", "meeting"),
    6: ("Weekly Coding Contest", 20, 0, 90, "Online", "study"),
    9: ("Campus Placement Talk", 17, 30, 60, "Main Auditorium", "event"),
    16: ("Resume Review with Mentor", 18, 0, 30, "Google Meet", "meeting"),
    20: ("College Hackathon", 9, 0, 600, "Innovation Lab", "event"),
}

# (sender, subject, body, hours ago, priority, action, reasoning). No reasoning means not processed yet.
_EMAILS = [
    (
        "Placement Cell <placements@example.edu>", "Register for the Example Fintech coding test",
        "Hi students,\n\nExample Fintech is hiring interns. Register for the online coding test by {in_3_days} at 6 PM.\n\nPlacement Cell",
        1, None, None, None,
    ),
    (
        "Prof. Meera Iyer <meera.iyer@example.edu>", "Networks quiz 2 next week",
        "Dear all,\n\nSubmit the TCP congestion control worksheet by {in_5_days} at 11:59 PM. Quiz 2 will be based on it.\n\nProf. Iyer",
        4, None, None, None,
    ),
    (
        "Prof. Arjun Rao <arjun.rao@example.edu>", "Reminder: Database Normalization assignment",
        "Hello class,\n\nThe normalization assignment closes tomorrow at 11:59 PM. Late work loses 20% per day.\n\nProf. Rao",
        9, "urgent", "create_task",
        "The deadline is tomorrow and late work loses 20% per day, so the assignment was added as an urgent task.",
    ),
    (
        "Google Careers <careers-noreply@example.com>", "Your application has moved to the interview stage",
        "Hi Asha,\n\nYour Software Engineer Intern application has moved to the interview stage. We will share time slots soon.",
        26, "high", "record_and_monitor",
        "An interview outranks regular study blocks, so interview preparation was given priority this week.",
    ),
    (
        "Prof. Sharma <prof.sharma@example.edu>", "Re: OS lab report extension request",
        "Asha,\n\nYou may submit the OS lab report a few days late. Please include the page-fault graphs.\n\nProf. Sharma",
        31, "high", "update_deadline",
        "The professor agreed to an extension, so the existing deadline was moved instead of adding a duplicate task.",
    ),
    (
        "Capstone Team <capstone-team@example.edu>", "Mid-semester report: who writes what",
        "Hey everyone, Asha takes the architecture section and Ravi does results. Let's finish the draft this week.",
        50, "medium", "create_task",
        "The team gave Asha the architecture section, so the capstone report was added to the task list.",
    ),
    (
        "Campus Library <library@example.edu>", "Library hours during exam season",
        "The library will stay open until midnight during the exam period.",
        74, "low", "no_action_needed", "This is general information with nothing to submit or attend.",
    ),
]

# (title, company, match score, skills, duties, experience, deadline in days, tone, strengths sentence)
_JOBS = [
    (
        "Backend Developer Intern", "Razorpay", 88.0, ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
        ["Build payment APIs", "Work on real-time webhooks", "Write automated tests"], 6,
        "StudentLife OS, my FastAPI project, taught me to validate every input and to ask for approval before a risky action. Payments need the same care.",
    ),
    (
        "Software Engineer Intern", "Google", 92.0, ["Python", "Data Structures", "Algorithms", "Distributed Systems"],
        ["Work on cloud infrastructure", "Design service APIs", "Review code with senior engineers"], 9,
        "I am planning a distributed key-value store to learn how leader election and log replication behave when machines fail.",
    ),
    (
        "Full-Stack Developer Intern", "Flipkart", 82.0, ["React", "TypeScript", "Python", "SQL"],
        ["Build customer-facing features", "Improve page speed", "Work with designers"], 13,
        "I enjoy owning a feature end to end, and I have built both the React interface and the Python backend of my main project.",
    ),
]


def _event(user: User, day: datetime, spec: tuple) -> CalendarEvent:
    title, hour, minute, length, location, kind = spec
    start = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return CalendarEvent(
        user_id=user.id, title=title, starts_at=start, ends_at=start + timedelta(minutes=length),
        location=location, event_type=kind,
        # Sample history must not trigger "new event" alerts.
        creation_notified=True,
    )


def seed_calendar(db: Session, user: User, today: datetime) -> None:
    """Weekly classes from four weeks ago to four weeks ahead. Today and tomorrow are seeded separately."""
    for offset in range(-28, 29):
        day = today + timedelta(days=offset)
        if offset not in (0, 1):
            db.add_all(_event(user, day, spec) for spec in _TIMETABLE.get(day.weekday(), []))
        if offset in _ONE_OFF:
            db.add(_event(user, day, _ONE_OFF[offset]))


def seed_emails(db: Session, user: User, now: datetime) -> None:
    dates = {f"in_{days}_days": f"{now + timedelta(days=days):%B %d, %Y}" for days in (3, 5)}
    for number, (sender, subject, body, hours, priority, action, reasoning) in enumerate(_EMAILS, 1):
        received = now - timedelta(hours=hours)
        body = body.format(**dates)
        db.add(EmailMessage(
            user_id=user.id, gmail_id=f"demo-{user.id}-{number}", sender=sender, subject=subject,
            snippet=" ".join(body.split())[:200], body=body, date_str=f"{received:%a, %d %b %Y %H:%M}",
            category="career" if "career" in sender.lower() or "placement" in sender.lower() else "academic",
            processing_status="processed" if reasoning else "new", priority=priority, action_type=action,
            requires_action=action in ("create_task", "update_deadline"), has_tasks_extracted=action == "create_task",
            reasoning=reasoning, processed_at=received if reasoning else None, created_at=received,
        ))


def seed_jobs(db: Session, user: User, now: datetime) -> None:
    for title, company, score, skills, duties, days, pitch in _JOBS:
        readiness = compute_role_readiness(db, user.id, title)
        strong, developing = readiness["technical_strengths"], readiness["developing_topics"]
        practice = f"My coding practice is strongest in {', '.join(strong[:3])}. " if strong else ""
        growth = f"I am now working on {', '.join(developing[:2])}." if developing else ""
        letter = "\n\n".join([
            f"Dear Hiring Team at {company},",
            f"I am a third-year B.Tech Computer Science student at Example Institute of Technology, applying for the {title} role.",
            pitch,
            f"{practice}{growth}".strip(),
            f"I would bring experience with {', '.join(skill for skill in skills if skill in ('Python', 'FastAPI', 'React', 'TypeScript', 'SQL', 'Docker'))} and a habit of finishing what I start. Thank you for your time.",
            f"Sincerely,\n{user.full_name}",
        ])
        db.add(ActiveJobPipeline(
            user_id=user.id, title=title, company=company, source="demo", match_score=score,
            description=f"{company} is looking for a {title}. " + ". ".join(duties) + ".",
            readiness_score=readiness["readiness_score"], role_match=readiness["role_match"], matched_role=readiness["matched_role"],
            required_skills=json.dumps(skills), technical_strengths=json.dumps(strong), developing_topics=json.dumps(developing),
            sop_draft=letter, sop_status="drafted",
            sop_generated_from=json.dumps(["profile.degree", "profile.college", "profile.skills", "job.company", "job.role_title"]),
            student_preferences=json.dumps({"tone_preference": "formal"}), experience_level="Internship / Entry Level",
            responsibilities=json.dumps(duties), deadline=f"{now + timedelta(days=days):%b %d, %Y}",
        ))


def seed_history(db: Session, user: User, now: datetime) -> None:
    activity = [
        (2, "morning_briefing_generated", "Generated morning briefing: 3 priorities", {}),
        (3, "approval_requested", "Approval requested: move 'Deep Work: Distributed Systems Revision'", {}),
        (
            3, "orchestration_decision", "Proposed moving a flexible study block to protect interview preparation.",
            {
                "orchestration_id": "orch-demo", "event_type": "calendar_conflict",
                "agents_consulted": ["management", "dsa", "job"],
                "agent_actions": [{"agent": "management", "action": "reschedule_event", "rationale": "Study sessions are flexible; interviews are not."}],
                "reasoning": "The Google application reached the interview stage, so preparation time comes first.",
            },
        ),
        (9, "inbox_processed", "Created 1 task from 'Reminder: Database Normalization assignment'", {}),
        (28, "sop_generated", "Drafted a statement of purpose for Backend Developer Intern at Razorpay", {}),
        (28, "readiness_computed", "Compared coding practice with the Backend Developer role", {}),
        (28, "role_matched", "Matched 'Backend Developer Intern' to the Backend Developer role", {}),
        (28, "job_parsed", "Read the Backend Developer Intern posting from Razorpay", {}),
        (31, "event_rescheduled", "Moved the OS lab report deadline after an extension", {}),
        (52, "sop_generated", "Drafted a statement of purpose for Software Engineer Intern at Google", {}),
        (52, "job_parsed", "Read the Software Engineer Intern posting from Google", {}),
    ]
    db.add_all(
        ActivityLog(user_id=user.id, activity_type=kind, message=message, metadata_json=json.dumps(data), created_at=now - timedelta(hours=hours))
        for hours, kind, message, data in activity
    )
    actions = [
        (2, "morning_briefing_workflow", "Today's tasks and events", "3 priorities, 1 schedule clash"),
        (9, "inbox_to_task_pipeline", "Reminder: Database Normalization assignment", "1 task created"),
        (28, "job_agent", "Backend Developer Intern at Razorpay", "Match 88%, statement of purpose drafted"),
        (31, "update_deadline", "Re: OS lab report extension request", "Deadline moved"),
    ]
    db.add_all(
        AgentAction(user_id=user.id, tool_name=tool, status="success", input_summary=given, output_summary=result, created_at=now - timedelta(hours=hours))
        for hours, tool, given, result in actions
    )
