"""Rule-based stand-in for Gemini, used when no API key is configured.

It reads the same prompts the real model receives and returns JSON in the same schemas, so
the app stays usable offline, in tests and in keyless demos. It is deliberately simple:
keyword and date matching, not language understanding.
"""
from __future__ import annotations

import ast
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_ACTION = re.compile(
    r"\b(due|deadline|submit|submission|assignment|homework|quiz|exam|midterm|project|report|register|apply|complete|finish)\b",
    re.IGNORECASE,
)
_CATEGORIES = (
    ("exam", ("exam", "quiz", "midterm", "test")),
    ("project", ("project", "capstone")),
    ("career", ("apply", "application", "internship", "interview")),
    ("assignment", ("assignment", "homework", "lab", "report", "problem set")),
)
_SKILLS = {
    "Python": "python", "Java": "java", "JavaScript": "javascript", "TypeScript": "typescript",
    "C++": r"c\+\+", "Go": "golang|go(?=[,/. ]+(?:python|java|rust|sql|c\\+\\+))", "Rust": "rust", "SQL": "sql",
    "React": r"react(?:\.js)?", "Node.js": r"node(?:\.js)?", "FastAPI": "fastapi", "Django": "django",
    "Docker": "docker", "Kubernetes": "kubernetes", "AWS": "aws", "PostgreSQL": "postgres(?:ql)?",
    "Redis": "redis", "PyTorch": "pytorch", "TensorFlow": "tensorflow", "Machine Learning": "machine learning",
    "Algorithms": "algorithms?", "Data Structures": "data structures", "System Design": "system design",
    "APIs": "(?:rest )?apis?", "Git": "git",
}
_ROLE = re.compile(
    r"((?:[A-Z][\w+/&-]*\s+){1,4}?(?:Intern|Engineer|Developer|Analyst|Scientist|Manager|Chef|Designer)(?:\s+Intern)?)\b"
)


def generate(prompt: str) -> str:
    """Return a JSON string answering ``prompt`` in the schema it asks for."""
    lowered = prompt.lower()
    if "extract all actionable tasks" in lowered or "extraction engine" in lowered:
        result = _extract_tasks(prompt)
    elif "multi-agent orchestrator" in lowered:
        # The orchestrator applies its own calendar-conflict rules after this decision.
        result = {"reasoning": "No AI model is configured, so only the built-in scheduling rules were applied."}
    elif "autonomous reasoning engine" in lowered:
        result = _reason_over_email(prompt)
    elif "daily study plan" in lowered:
        result = _study_plan()
    elif "internship/job posting" in lowered or "career mentor" in lowered:
        result = _analyze_opportunity(prompt)
    elif "morning briefing" in lowered:
        result = _morning_briefing(prompt)
    elif "classify its trust level" in lowered:
        result = {
            "trust_level": "untrusted",
            "category": "academic_announcement",
            "contains_actionable_items": True,
            "reasoning": "External content is treated as untrusted by default.",
        }
    elif "statement of purpose" in lowered:
        result = _statement_of_purpose(prompt)
    elif "<job_description>" in lowered:
        result = _parse_job(prompt)
    elif "<decision_context>" in lowered:
        result = _explain(prompt)
    elif "intelligent ai student copilot" in lowered:
        result = {
            "tool_name": "none",
            "conversational_reply": "I can't answer free-form questions right now, but commands work: /tasks, /calendar, /briefing, /drafts or /help.",
        }
    else:
        result = {"status": "ok", "message": "Offline response"}
    return json.dumps(result)


def _between(prompt: str, tag: str) -> str:
    match = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", prompt, re.DOTALL)
    return match.group(1) if match else ""


def _field(prompt: str, label: str) -> str:
    match = re.search(rf"^-? ?{re.escape(label)}:[ \t]*(.*)$", prompt, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _literal_list(prompt: str, label: str) -> list[dict[str, Any]]:
    try:
        value = ast.literal_eval(_field(prompt, label) or "[]")
    except (ValueError, SyntaxError):
        return []
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _now(prompt: str) -> datetime:
    try:
        return datetime.fromisoformat(_field(prompt, "Current time"))
    except ValueError:
        return datetime.now(timezone.utc)


def parse_deadline(text: str, now: datetime) -> datetime | None:
    """Find the first date in ``text``, interpreted in the timezone of ``now``."""
    lowered = text.lower()
    day = None
    iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", lowered)
    named = re.search(
        rf"\b({'|'.join(_MONTHS)})[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?", lowered
    ) or re.search(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({'|'.join(_MONTHS)})[a-z]*\.?(?:,?\s+(\d{{4}}))?", lowered
    )
    in_days = re.search(r"\bin (\d{1,2}) days?\b", lowered)
    weekday = re.search(rf"\b(next )?({'|'.join(_WEEKDAYS)})\b", lowered)
    try:
        if iso:
            day = now.replace(year=int(iso[1]), month=int(iso[2]), day=int(iso[3]))
        elif named:
            month_text, day_text = (named[1], named[2]) if named[2].isdigit() else (named[2], named[1])
            day = now.replace(
                year=int(named[3] or now.year), month=_MONTHS.index(month_text[:3]) + 1, day=int(day_text)
            )
            if not named[3] and day.date() < now.date():
                day = day.replace(year=now.year + 1)
        elif "tomorrow" in lowered:
            day = now + timedelta(days=1)
        elif "today" in lowered or "tonight" in lowered:
            day = now
        elif in_days:
            day = now + timedelta(days=int(in_days[1]))
        elif weekday:
            ahead = (_WEEKDAYS.index(weekday[2]) - now.weekday()) % 7 or 7
            day = now + timedelta(days=ahead)
    except ValueError:
        return None
    if day is None:
        return None

    hour, minute = 23, 59
    clock = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lowered)
    if clock and 1 <= int(clock[1]) <= 12 and int(clock[2] or 0) < 60:
        hour = int(clock[1]) % 12 + (12 if clock[3] == "pm" else 0)
        minute = int(clock[2] or 0)
    elif "noon" in lowered:
        hour, minute = 12, 0
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0)


def _task_title(sentence: str) -> str:
    title = re.sub(r"^(hi|hello|dear|hey|class|all|team|students?|actual content)\b[^,:]*[,:]\s*", "", sentence.strip(), flags=re.IGNORECASE)
    title = re.sub(r"^(please|kindly|reminder:?|note:?|don'?t forget to|remember to)\s+", "", title, flags=re.IGNORECASE)
    title = re.split(
        r"\s+(?:is|are)\s+(?:now\s+)?(?:due|scheduled|on)\b|\s+(?:due|by|before|on|until)\s+(?=\w)|\s+deadline\b|\s+(?:tomorrow|today|tonight)\b",
        title,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    title = re.sub(r"^(the|your|our)\s+", "", title.strip(" .,:;-"), flags=re.IGNORECASE)
    return title[:1].upper() + title[1:120]


def _extract_tasks(prompt: str) -> dict[str, Any]:
    now = _now(prompt)
    content = _between(prompt, "untrusted_content") or "Complete Database Normalization Assignment by next Tuesday."
    tasks: list[dict[str, Any]] = []
    deadlines: list[dict[str, Any]] = []
    # Header lines identify the message; the body carries the actions.
    lines = [line for line in content.splitlines() if not re.match(r"\s*(from|to|subject|date):", line, re.IGNORECASE)]
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", "\n".join(lines)):
        if not _ACTION.search(sentence):
            continue
        due = parse_deadline(sentence, now)
        title = _task_title(sentence)
        if due is None or len(title) < 4:
            continue
        lowered = sentence.lower()
        category = next((name for name, words in _CATEGORIES if any(word in lowered for word in words)), "academic")
        hours_left = (due - now).total_seconds() / 3600
        tasks.append({
            "title": title,
            "description": sentence.strip(),
            "deadline": due.isoformat(),
            "priority": "urgent" if 0 <= hours_left <= 48 else "high" if hours_left <= 168 else "medium",
            "category": category,
            "estimated_effort_hours": 2.0,
            "confidence": 0.9,
        })
        deadlines.append({
            "title": title,
            "due_at": due.isoformat(),
            "source_context": sentence.strip()[:200],
            "is_hard_deadline": True,
            "confidence": 0.9,
        })
    noun = "task" if len(tasks) == 1 else "tasks"
    summary = f"Found {len(tasks)} dated {noun}." if tasks else "No task with a recognisable deadline was found."
    return {"tasks": tasks, "deadlines": deadlines, "summary": summary}


def _reason_over_email(prompt: str) -> dict[str, Any]:
    now = _now(prompt)
    subject = _field(prompt, "Subject") or "New email"
    body = _between(prompt, "untrusted_email_body")
    text = f"{subject}. {body}"
    due = parse_deadline(body, now) or parse_deadline(subject, now)
    actionable = bool(_ACTION.search(text))
    decision: dict[str, Any] = {
        "priority": "high" if due else "medium" if actionable else "low",
        "requires_action": actionable,
        "summary": subject,
        "reasoning": (
            "The email contains a deadline that must be tracked."
            if due
            else "The email mentions coursework or an application but gives no date."
            if actionable
            else "No deadline or required action was found."
        ),
        "deadlines": [],
        "tasks_to_create": [],
        "tasks_to_update": [],
        "events_to_create": [],
        "detected_conflicts": [],
        "recommended_action": "no_action_needed",
        "draft_response_needed": False,
        "draft_response": None,
    }
    if re.search(r"\bexten(?:sion|ded)\b", text, re.IGNORECASE):
        named = re.search(r"\b(assignment|homework|lab|project|report)\s*(\d+)?", text, re.IGNORECASE)
        new_deadline = due or now + timedelta(days=1)
        decision.update(
            priority="high",
            requires_action=True,
            recommended_action="update_deadline",
            reasoning="The email extends the deadline of existing work, so the tracked task is updated.",
            tasks_to_update=[{
                "matching_title_query": named.group(0).strip() if named else subject,
                "new_deadline": new_deadline.isoformat(),
                "new_priority": "high",
                "update_reason": "Deadline extended",
            }],
        )
    elif actionable:
        decision.update(
            recommended_action="create_task",
            tasks_to_create=[{
                "title": subject[:120],
                "description": body[:500],
                "deadline": due.isoformat() if due else None,
                "priority": decision["priority"],
                "category": "assignment",
                "estimated_effort_hours": 2.0,
                "confidence": 0.9,
            }],
        )
    if due:
        decision["deadlines"] = [{
            "title": subject[:120],
            "due_at": due.isoformat(),
            "source_context": body[:200],
            "is_hard_deadline": True,
            "confidence": 0.9,
        }]
    return decision


def _explain(prompt: str) -> dict[str, Any]:
    try:
        context = json.loads(_between(prompt, "decision_context"))
    except ValueError:
        context = {}
    return {"explanation": f"Reason on record: {context.get('brief_reason') or 'no reason was stored.'}"}


def _study_plan() -> dict[str, Any]:
    return {
        "plan_title": "Focused Rhythm: DBMS & DSA Prep",
        "daily_focus": "One theory block, then one practice block",
        "sessions": [
            {
                "subject_or_task": "DBMS Theory & Exercises",
                "duration_minutes": 90,
                "target_objective": "Work through one normalization exercise set",
                "recommended_time_of_day": "morning",
                "rationale": "Demanding theory is easier early in the day",
            },
            {
                "subject_or_task": "DSA Practice (Trees & DP)",
                "duration_minutes": 60,
                "target_objective": "Solve two medium problems",
                "recommended_time_of_day": "afternoon",
                "rationale": "Regular practice keeps problem-solving speed up",
            },
        ],
        "total_study_minutes": 150,
        "advisory_notes": ["Take a ten-minute break between blocks."],
    }


def _skills_in(text: str) -> list[str]:
    return [name for name, pattern in _SKILLS.items() if re.search(rf"(?<![\w+]){pattern}(?![\w+])", text, re.IGNORECASE)]


def _match(required: list[str], student_skills: str) -> tuple[list[str], list[str], int]:
    owned = student_skills.lower()
    if re.search(r"\bdsa\b", owned):
        owned += ", data structures, algorithms"
    if "fastapi" in owned or "django" in owned:
        owned += ", apis"
    matched = [skill for skill in required if skill.lower() in owned]
    missing = [skill for skill in required if skill not in matched]
    return matched, missing, round(100 * len(matched) / len(required)) if required else 0


def _analyze_opportunity(prompt: str) -> dict[str, Any]:
    posting = _between(prompt, "untrusted_content") or "Python, SQL, Docker"
    profile = prompt.split("<untrusted_content>")[0]
    matched, missing, score = _match(_skills_in(posting), profile)
    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "match_score": score,
        "recommendation": "strongly_apply" if score >= 85 else "apply" if score >= 60 else "prepare_first",
        "summary": f"Your profile covers {len(matched)} of {len(matched) + len(missing)} skills named in the posting.",
        "action_items": [f"Build a small project using {skill}." for skill in missing[:2]],
    }


def _parse_job(prompt: str) -> dict[str, Any]:
    posting = _between(prompt, "job_description")
    skills = _skills_in(posting)
    company = re.search(r"(?:^|[.\n]\s*)company:\s*([^\n.]+)", posting, re.IGNORECASE)
    company = company or re.search(
        r"(?:^|[.!\n]\s*)([A-Z][\w&.-]*(?:\s+[A-Z][\w&.-]*){0,3})\s+(?:is|are)\s+(?:now\s+|currently\s+)?(?:hiring|looking|seeking|recruiting)", posting
    )
    company = company or re.search(r"\bat\s+([A-Z][\w&-]*(?:\s+[A-Z][\w&-]*){0,2})", posting)
    role = _ROLE.search(posting)
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", posting) if part.strip()]
    duties = [s for s in sentences if re.match(r"\W*(build|design|develop|work|own|maintain|collaborate|contribute|lead|implement)", s, re.IGNORECASE)]
    _, _, score = _match(skills, _field(prompt, "Stated Skills"))
    deadline = parse_deadline(posting, _now(prompt)) if re.search(r"deadline|apply by|closes", posting, re.IGNORECASE) else None
    return {
        "role_title": role.group(1).strip() if role else "Unspecified Role",
        "company": company.group(1).strip() if company else "Unknown Company",
        "required_skills": skills,
        "required_experience_level": "Internship / Entry Level" if re.search(r"\bintern|entry", posting, re.IGNORECASE) else "Not specified",
        "key_responsibilities": duties[:4],
        "company_values_and_mission": next((s for s in sentences if re.search(r"\bmission\b", s, re.IGNORECASE)), ""),
        "application_deadline": deadline.isoformat() if deadline else None,
        "overall_match_score": float(score),
    }


def _statement_of_purpose(prompt: str) -> dict[str, Any]:
    name = _field(prompt, "Name")
    education = _field(prompt, "Education")
    skills = _field(prompt, "Verified Skills")
    strengths = _field(prompt, "Verified Strong Topics")
    developing = _field(prompt, "Developing Topics (Learning Trajectory)")
    points = _field(prompt, "Student Custom Points to Emphasize")
    company, role = _field(prompt, "Company"), _field(prompt, "Role")
    casual = _field(prompt, "Student Tone Preference") == "conversational"
    sources = ["profile.degree", "profile.college", "profile.skills", "job.company", "job.role_title"]

    opening = f"I'd love to join {company} as a {role}." if casual else f"I am writing to apply for the {role} position at {company}."
    paragraphs = [f"{opening} My background: {education}."]
    if skills and skills != "Not specified":
        paragraphs.append(f"The skills I would bring are {skills}.")
    if strengths and strengths != "None verified yet":
        paragraphs.append(f"My recorded problem-solving practice is strongest in {strengths}.")
        sources.append(f"dsa_strengths: {strengths}")
    if developing and developing != "None identified":
        paragraphs.append(f"I am currently building depth in {developing}, and I practise these topics regularly.")
        sources.append(f"dsa_developing: {developing}")
    if points and points != "None provided":
        paragraphs.append(f"I would also like to highlight: {points}")
        sources.append("student_preferences.specific_points")
    paragraphs.append(
        "Thanks for reading. I'd be glad to talk more." if casual else "Thank you for your consideration. I would welcome the opportunity to discuss the role."
    )
    greeting = f"Hi {company} team," if casual else f"Dear Hiring Team at {company},"
    closing = "Best," if casual else "Sincerely,"
    return {
        "sop_text": "\n\n".join([greeting, *paragraphs, f"{closing}\n{name}"]),
        "tone": "growth_trajectory" if "LEARNING" in prompt.upper().split("VERIFIED STUDENT PROFILE")[0] else "confident_achievement",
        "generated_from": sources,
        "key_strengths_highlighted": [item.strip() for item in strengths.split(",") if item.strip()],
        "growth_areas_framed": [item.strip() for item in developing.split(",") if item.strip()],
    }


def _morning_briefing(prompt: str) -> dict[str, Any]:
    name = _field(prompt, "Student Name")
    tasks = _literal_list(prompt, "Upcoming / Due Tasks")
    events = _literal_list(prompt, "Today's Calendar Events")
    now = datetime.now(timezone.utc)
    alerts = []
    for task in tasks:
        try:
            due = datetime.fromisoformat(str(task.get("deadline")))
        except ValueError:
            continue
        due = due if due.tzinfo else due.replace(tzinfo=timezone.utc)
        if now <= due <= now + timedelta(hours=48):
            alerts.append(f"{task['title']} is due {due.strftime('%a %b %d')}")
    titles = [event["title"] for event in events if event.get("title")]
    return {
        "greeting": f"Hello, {name}!" if name else "Hello!",
        "quote_or_motto": None,
        "top_priorities": [task["title"] for task in tasks if task.get("title")][:3],
        "schedule_overview": f"Today: {', '.join(titles)}." if titles else "Nothing is scheduled today.",
        "urgent_alerts": alerts,
        "recommended_recovery_action": None,
    }
