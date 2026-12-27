---
name: studentlife
description: Plan a student's day, check deadlines, schedule study time, triage course email and prepare for job applications using the StudentLife OS tools.
---

# StudentLife

## What should I do today?
1. Call `get_student_profile` for the timezone, then `get_tasks` with status `pending`, `get_deadlines` and `get_calendar` with `start_date` set to today.
2. Order the work: due within 24 hours first, then interviews and exams, then everything else.
3. Suggest at most three priorities, each with a free time slot.

## Add something to the calendar
1. Call `detect_conflicts` for the time.
2. If it is free, call `create_calendar_event`.
3. If it clashes with a study block, call `reschedule_event` for the study block. This creates a request that the student must approve.
4. If it clashes with a class, exam or interview, suggest another time.

## Check email
1. Call `list_gmail_messages` to read messages.
2. Call `scan_gmail_inbox` only when the student wants new emails turned into tasks.

## Prepare for a job
1. Call `search_opportunities`, then `analyze_skill_gap` with the skills it asks for.
2. Call `get_dsa_progress` and suggest practice in the weakest topic.
