"""Fictional demo workspace, used by the public demo and ``npm run seed``."""
import json
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.db.demo_history import seed_calendar, seed_emails, seed_history, seed_jobs
from app.models.application import Application
from app.models.approval_request import ApprovalRequest
from app.models.assignment import Assignment
from app.models.calendar_event import CalendarEvent
from app.models.course import Course
from app.models.deadline import Deadline
from app.models.dsa_problem import DSAProblem
from app.models.exam import Exam
from app.models.leetcode_state import LeetCodeState
from app.models.note import Note
from app.models.opportunity import Opportunity
from app.models.project import Project
from app.models.student_profile import StudentProfile, User
from app.models.study_material import StudyMaterial
from app.models.study_plan import StudyPlan
from app.models.study_session import StudySession
from app.models.task import Task
from app.services.dsa_service import DSAService

DEMO_NAME = "Asha Demo"
DEMO_TIMEZONE = "Asia/Kolkata"


def seed_demo_workspace(db: Session, user: User) -> None:
    """Fill an empty workspace with a fictional student's data."""
    user.full_name = DEMO_NAME
    db.add(StudentProfile(
        user_id=user.id,
        college="Example Institute of Technology",
        degree="B.Tech Computer Science & Engineering",
        year=3,
        cgpa=8.8,
        skills="Python, FastAPI, React, TypeScript, SQL, DSA, System Design, Docker",
        target_roles="Software Engineer Intern, Backend Developer, Full-Stack Developer",
        target_companies="Google, Microsoft, Amazon, Flipkart, Razorpay",
        available_study_hours=5.0,
        preferred_study_times="Evenings (6 PM – 10 PM), Early mornings (6 AM – 8 AM)",
        preferred_locations="Hyderabad, Bangalore, Remote",
        timezone=DEMO_TIMEZONE,
    ))
    db.commit()

    # Class times are local to the demo student, not UTC.
    now = datetime.now(ZoneInfo(DEMO_TIMEZONE))
    today = now.replace(minute=0, second=0, microsecond=0)

    # Courses
    courses = [
        Course(user_id=user.id, code="CS301", name="Database Management Systems", semester="Current semester"),
        Course(user_id=user.id, code="CS302", name="Operating Systems", semester="Current semester"),
        Course(user_id=user.id, code="CS303", name="Computer Networks", semester="Current semester"),
        Course(user_id=user.id, code="CS304", name="Design & Analysis of Algorithms", semester="Current semester"),
        Course(user_id=user.id, code="CS399", name="Capstone Project", semester="Current semester"),
    ]
    db.add_all(courses)
    db.flush()

    # Calendar Events (5 today, with a conflict)
    events = [
        CalendarEvent(
            user_id=user.id,
            title="Database Systems Lecture",
            starts_at=today.replace(hour=10, minute=0),
            ends_at=today.replace(hour=11, minute=30),
            location="Auditorium Hall B",
            event_type="class",
        ),
        CalendarEvent(
            user_id=user.id,
            title="Operating Systems Lab",
            starts_at=today.replace(hour=14, minute=0),
            ends_at=today.replace(hour=15, minute=30),
            location="CS Lab 2",
            event_type="lab",
        ),
        CalendarEvent(
            user_id=user.id,
            title="Capstone Project Team Sync",
            starts_at=today.replace(hour=16, minute=0),
            ends_at=today.replace(hour=17, minute=0),
            location="Google Meet",
            event_type="meeting",
        ),
        CalendarEvent(
            user_id=user.id,
            title="DSA Problem Solving (Graphs & Trees)",
            starts_at=today.replace(hour=16, minute=30),  # Overlaps with Team Sync!
            ends_at=today.replace(hour=17, minute=30),
            location="Study Room 3",
            event_type="study",
        ),
        CalendarEvent(
            user_id=user.id,
            title="Deep Work: Distributed Systems Revision",
            starts_at=today.replace(hour=19, minute=0),
            ends_at=today.replace(hour=20, minute=30),
            location="Home Desk",
            event_type="study",
        ),
        # Tomorrow
        CalendarEvent(
            user_id=user.id,
            title="Computer Networks Tutorial",
            starts_at=(today + timedelta(days=1)).replace(hour=9, minute=0),
            ends_at=(today + timedelta(days=1)).replace(hour=10, minute=0),
            location="Room 204",
            event_type="class",
        ),
        CalendarEvent(
            user_id=user.id,
            title="Mock Interview Practice",
            starts_at=(today + timedelta(days=1)).replace(hour=15, minute=0),
            ends_at=(today + timedelta(days=1)).replace(hour=16, minute=0),
            location="Career Center",
            event_type="meeting",
        ),
    ]
    db.add_all(events)
    seed_calendar(db, user, today)
    db.flush()

    # Tasks & Deadlines (urgent + normal mix)
    end_of_day = today.replace(hour=23, minute=59)
    d1 = end_of_day + timedelta(days=1)
    d2 = end_of_day + timedelta(days=2)
    d3 = end_of_day + timedelta(days=4)
    d4 = end_of_day + timedelta(days=7)

    tasks = [
        Task(
            user_id=user.id,
            title="Submit Database Normalization Assignment",
            description="Complete BCNF and 3NF functional dependency proofs. Include examples from Auditorium database schema.",
            priority="urgent",
            status="pending",
            deadline=d1,
            category="academic",
            estimated_effort_hours=3,
        ),
        Task(
            user_id=user.id,
            title="Implement LRU Cache & Min-Heap for Interview Prep",
            description="Solve top 5 Amazon tagged questions on LeetCode. Focus on time/space complexity analysis.",
            priority="high",
            status="pending",
            deadline=d2,
            category="career",
            estimated_effort_hours=4,
        ),
        Task(
            user_id=user.id,
            title="Review Operating Systems Virtual Memory Slides",
            description="Page tables, TLB hits, and page replacement algorithms (LRU, FIFO, Optimal).",
            priority="medium",
            status="pending",
            deadline=d3,
            category="academic",
            estimated_effort_hours=2,
        ),
        Task(
            user_id=user.id,
            title="Update Resume with StudentLife OS Project",
            description="Add FastAPI, Gemini integration, and Telegram bot bullet points.",
            priority="high",
            status="pending",
            deadline=d4,
            category="career",
            estimated_effort_hours=1,
        ),
        Task(
            user_id=user.id,
            title="Write Capstone Project Mid-Semester Report",
            description="System architecture diagrams, tech stack justification, and progress milestones.",
            priority="high",
            status="in_progress",
            deadline=d3,
            category="academic",
            estimated_effort_hours=5,
        ),
        Task(
            user_id=user.id,
            title="Practice System Design: URL Shortener",
            description="Cover high-level design, database schema, caching strategy, and load balancing.",
            priority="medium",
            status="pending",
            deadline=d4,
            category="career",
            estimated_effort_hours=3,
        ),
    ]
    db.add_all(tasks)

    deadlines = [
        Deadline(
            user_id=user.id,
            title="Database Normalization Assignment Due",
            due_at=d1,
            is_confirmed=True,
            source="canvas",
        ),
        Deadline(
            user_id=user.id,
            title="Google Summer Internship Applications Close",
            due_at=d2,
            is_confirmed=True,
            source="careers",
        ),
        Deadline(
            user_id=user.id,
            title="OS Lab Report Submission",
            due_at=d3,
            is_confirmed=True,
            source="canvas",
        ),
        Deadline(
            user_id=user.id,
            title="Capstone Mid-Semester Report",
            due_at=d3,
            is_confirmed=True,
            source="department",
        ),
    ]
    db.add_all(deadlines)

    # Assignments
    assignments = [
        Assignment(
            user_id=user.id,
            course_name="Database Management Systems",
            title="Normalization to BCNF – Functional Dependencies",
            description="Given a set of FDs, decompose relations to BCNF. Show lossless-join and dependency preservation.",
            due_at=d1,
            status="pending",
        ),
        Assignment(
            user_id=user.id,
            course_name="Operating Systems",
            title="Virtual Memory Simulation Lab",
            description="Implement FIFO, LRU, and Optimal page replacement algorithms in Python. Compare hit ratios.",
            due_at=d3,
            status="pending",
        ),
        Assignment(
            user_id=user.id,
            course_name="Computer Networks",
            title="TCP Congestion Control Analysis",
            description="Trace TCP Reno and CUBIC behavior through packet captures. Analyze slow-start and congestion avoidance.",
            due_at=d4,
            status="pending",
        ),
        Assignment(
            user_id=user.id,
            course_name="Design & Analysis of Algorithms",
            title="Dynamic Programming Problem Set",
            description="Solve: Longest Common Subsequence, Matrix Chain Multiplication, and Knapsack (0/1 and Unbounded).",
            due_at=d2,
            status="submitted",
        ),
    ]
    db.add_all(assignments)

    # Exams
    exams = [
        Exam(
            user_id=user.id,
            course_name="Database Management Systems",
            title="DBMS Mid-Semester Exam",
            starts_at=today.replace(hour=10) + timedelta(days=12),
            notes="Covers: ER diagrams, Relational Algebra, SQL, Normalization up to BCNF.",
        ),
        Exam(
            user_id=user.id,
            course_name="Operating Systems",
            title="OS Mid-Semester Exam",
            starts_at=today.replace(hour=10) + timedelta(days=14),
            notes="Covers: Process scheduling, Synchronization, Deadlocks, Memory management.",
        ),
        Exam(
            user_id=user.id,
            course_name="Design & Analysis of Algorithms",
            title="DAA Mid-Semester Exam",
            starts_at=today.replace(hour=10) + timedelta(days=16),
            notes="Covers: Divide & Conquer, Greedy, DP, Graph algorithms (BFS, DFS, Dijkstra).",
        ),
    ]
    db.add_all(exams)

    # Study Sessions
    sessions = [
        StudySession(
            user_id=user.id,
            topic="DBMS: Normalization Deep Dive",
            planned_start=today.replace(hour=19, minute=0),
            planned_end=today.replace(hour=20, minute=30),
            status="planned",
            notes="Focus on BCNF decomposition algorithm and examples.",
        ),
        StudySession(
            user_id=user.id,
            topic="DSA: Graph Traversals (BFS, DFS, Topological Sort)",
            planned_start=(today + timedelta(days=1)).replace(hour=18, minute=0),
            planned_end=(today + timedelta(days=1)).replace(hour=19, minute=30),
            status="planned",
            notes="Solve at least 3 LeetCode medium problems.",
        ),
        StudySession(
            user_id=user.id,
            topic="OS: Virtual Memory & Page Replacement",
            planned_start=(today + timedelta(days=2)).replace(hour=18, minute=0),
            planned_end=(today + timedelta(days=2)).replace(hour=20, minute=0),
            status="planned",
            notes="Implement FIFO and LRU simulators. Compare page fault rates.",
        ),
        StudySession(
            user_id=user.id,
            topic="Computer Networks: TCP/IP Stack Revision",
            planned_start=(today - timedelta(days=1)).replace(hour=19, minute=0),
            planned_end=(today - timedelta(days=1)).replace(hour=20, minute=0),
            actual_start=(today - timedelta(days=1)).replace(hour=19, minute=10),
            actual_end=(today - timedelta(days=1)).replace(hour=20, minute=5),
            status="completed",
            notes="Covered application, transport, and network layers. Need to revisit sliding window.",
        ),
    ]
    db.add_all(sessions)

    # DSA Problems (solved history)
    today_date = now.date()
    # (title, topic, difficulty, attempts, days ago, needs revision)
    solved = [
        ("Two Sum", "Arrays & Hashing", "easy", 1, 20, False),
        ("Contains Duplicate", "Arrays & Hashing", "easy", 1, 19, False),
        ("Group Anagrams", "Arrays & Hashing", "medium", 2, 17, False),
        ("Top K Frequent Elements", "Arrays & Hashing", "medium", 2, 16, False),
        ("Valid Palindrome", "Two Pointers", "easy", 1, 15, False),
        ("3Sum", "Two Pointers", "medium", 3, 14, True),
        ("Container With Most Water", "Two Pointers", "medium", 2, 13, False),
        ("Best Time to Buy and Sell Stock", "Sliding Window", "easy", 1, 12, False),
        ("Longest Substring Without Repeating Characters", "Sliding Window", "medium", 2, 11, False),
        ("Merge Two Sorted Lists", "Design / Linked List", "easy", 1, 10, False),
        ("LRU Cache", "Design / Linked List", "medium", 3, 2, True),
        ("Reverse Linked List", "Design / Linked List", "easy", 1, 9, False),
        ("Maximum Depth of Binary Tree", "Trees", "easy", 1, 8, False),
        ("Binary Tree Level Order Traversal", "Trees", "medium", 2, 6, False),
        ("Validate Binary Search Tree", "Trees", "medium", 2, 5, False),
        ("Number of Islands", "Graphs", "medium", 1, 4, False),
        ("Course Schedule", "Graphs", "medium", 2, 3, True),
        ("Word Ladder", "Graphs", "hard", 4, 1, True),
        ("Climbing Stairs", "Dynamic Programming", "easy", 1, 7, False),
        ("Longest Increasing Subsequence", "Dynamic Programming", "medium", 2, 0, False),
        ("Rotate Image", "Math & Linear Algebra", "medium", 2, 18, False),
        ("Combine Two Tables", "SQL & Databases", "easy", 1, 21, False),
    ]
    dsa_problems = [
        DSAProblem(
            user_id=user.id, title=title, topic=topic, difficulty=difficulty, attempts=attempts,
            solved_on=today_date - timedelta(days=days), needs_revision=revise,
        )
        for title, topic, difficulty, attempts, days, revise in solved
    ]
    levels = Counter(problem.difficulty for problem in dsa_problems)
    db.add(LeetCodeState(
        user_id=user.id, leetcode_username="asha-demo (sample)", total_solved=len(dsa_problems),
        easy_solved=levels["easy"], medium_solved=levels["medium"], hard_solved=levels["hard"],
        streak=22, active_days=22, ranking=214530, last_polled_at=now,
    ))
    db.add_all(dsa_problems)
    db.commit()
    DSAService.sync_progress(db, user.id)

    # Opportunities (internships/jobs)
    opportunities = [
        Opportunity(
            user_id=user.id,
            title="Software Engineer Intern",
            company="Google",
            description="Work on Google Cloud infrastructure. Focus on distributed systems and API design. Python/Go preferred.",
            source="careers",
            url="https://careers.google.com/jobs/internships",
            required_skills="Python, Distributed Systems, Data Structures, Algorithms",
            match_score=92.0,
        ),
        Opportunity(
            user_id=user.id,
            title="Backend Developer Intern",
            company="Razorpay",
            description="Build high-throughput payment processing APIs. FastAPI/Django experience preferred. Work on real-time webhooks.",
            source="linkedin",
            url="https://razorpay.com/careers",
            required_skills="Python, FastAPI, PostgreSQL, Redis, Docker",
            match_score=88.0,
        ),
        Opportunity(
            user_id=user.id,
            title="SDE Intern – Platform Team",
            company="Microsoft",
            description="Contribute to Azure platform services. Strong CS fundamentals required. C++/Python.",
            source="careers",
            url="https://careers.microsoft.com/students",
            required_skills="C++, Python, System Design, OS concepts",
            match_score=85.0,
        ),
        Opportunity(
            user_id=user.id,
            title="Full-Stack Developer Intern",
            company="Flipkart",
            description="Build customer-facing features on Flipkart's e-commerce platform. React + Java/Python backend.",
            source="campus",
            url="https://flipkart.com/careers",
            required_skills="React, TypeScript, Python, SQL",
            match_score=82.0,
        ),
    ]
    db.add_all(opportunities)

    # Study Plans
    plans = [
        StudyPlan(
            user_id=user.id,
            title="DBMS Mid-Sem Preparation Plan",
            target_date=now + timedelta(days=12),
            plan_json=json.dumps({
                "weeks": [
                    {"week": 1, "topics": ["ER Diagrams", "Relational Model", "SQL Basics"], "hours": 10},
                    {"week": 2, "topics": ["Normalization", "Transactions", "Concurrency Control"], "hours": 12},
                ],
                "resources": ["Navathe Textbook Ch. 1-8", "Gate Smasher YouTube playlist"],
            }),
            status="active",
        ),
        StudyPlan(
            user_id=user.id,
            title="DSA Interview Prep – 30 Day Sprint",
            target_date=now + timedelta(days=30),
            plan_json=json.dumps({
                "daily_target": 3,
                "topics_order": ["Arrays", "Strings", "Linked Lists", "Trees", "Graphs", "DP", "Heaps", "Design"],
                "total_problems": 90,
            }),
            status="active",
        ),
    ]
    db.add_all(plans)

    # Projects
    projects = [
        Project(
            user_id=user.id,
            title="StudentLife OS – AI-Powered Student Copilot",
            description="Full-stack app with FastAPI backend, React frontend AI agent, Gemini integration, and Telegram bot.",
            due_at=now + timedelta(days=45),
            status="in_progress",
        ),
        Project(
            user_id=user.id,
            title="Distributed Key-Value Store",
            description="Implement a Raft-consensus based KV store in Python. Supports leader election, log replication, and snapshots.",
            due_at=now + timedelta(days=60),
            status="planned",
        ),
    ]
    db.add_all(projects)

    # Notes
    notes = [
        Note(
            user_id=user.id,
            title="DBMS: BCNF Decomposition Algorithm",
            content="1. Find an FD X→Y that violates BCNF\n2. Decompose R into R1(XY) and R2(R-Y)\n3. Repeat until all relations are in BCNF\n\nKey insight: BCNF decomposition is always lossless-join but may NOT preserve all FDs.",
            topics_json=json.dumps(["DBMS", "Normalization", "BCNF"]),
        ),
        Note(
            user_id=user.id,
            title="OS: Page Replacement Algorithms Comparison",
            content="FIFO: Simple but suffers Belady's anomaly\nLRU: Optimal among online algorithms, needs hardware support\nOptimal: Theoretical best, replaces page used farthest in future\n\nLRU approximation: Clock algorithm (second-chance).",
            topics_json=json.dumps(["OS", "Virtual Memory", "Page Replacement"]),
        ),
        Note(
            user_id=user.id,
            title="Interview Tip: STAR Method",
            content="Situation: Describe the context\nTask: What was your responsibility\nAction: What you specifically did\nResult: Quantifiable outcome\n\nAlways have 3-4 STAR stories ready for behavioral rounds.",
            topics_json=json.dumps(["Interview Prep", "Behavioral"]),
        ),
    ]
    db.add_all(notes)

    # Study Materials
    materials = [
        StudyMaterial(
            user_id=user.id,
            title="Navathe DBMS Chapter 7-8 Summary",
            material_type="summary",
            content="Covers normalization from 1NF through BCNF with worked examples. Key takeaway: minimal cover of FDs before decomposition.",
            topics_json=json.dumps(["DBMS", "Normalization"]),
        ),
        StudyMaterial(
            user_id=user.id,
            title="Striver's SDE Sheet – Graph Section",
            material_type="resource",
            content="BFS, DFS, Dijkstra, Bellman-Ford, Floyd-Warshall, Topological Sort, MST (Prim's & Kruskal's). 25 problems total.",
            topics_json=json.dumps(["DSA", "Graphs"]),
        ),
    ]
    db.add_all(materials)

    # Pending Approval Requests
    approvals = [
        ApprovalRequest(
            user_id=user.id,
            action_type="send_email_draft",
            description="Send drafted email reply to Prof. Sharma: 'Re: OS Lab Report Extension Request'",
            metadata_json=json.dumps({
                "draft_id": "mock-draft-101",
                "to": "prof.sharma@example.edu",
                "subject": "Re: OS Lab Report Extension Request",
                "body": "Dear Professor Sharma,\n\nThank you for considering my request. I have finished the kernel trace benchmarks and will submit the final PDF by tonight.\n\nSincerely,\nAsha",
            }),
            status="pending",
        ),
        ApprovalRequest(
            user_id=user.id,
            action_type="send_email_draft",
            description="Send email to Google Recruiter: 'Re: Summer Internship Follow-up'",
            metadata_json=json.dumps({
                "draft_id": "mock-draft-102",
                "to": "recruiter@example.com",
                "subject": "Re: Summer Internship Follow-up",
                "body": "Hello,\n\nThank you for the update on my application. I'm very excited about the opportunity and look forward to the next steps.\n\nBest regards,\nAsha",
            }),
            status="pending",
        ),
    ]
    db.add_all(approvals)

    # The signature flow: approving this moves a study block out of the way of a more important event.
    revision = next(event for event in events if event.title.startswith("Deep Work"))
    new_start = (today + timedelta(days=3)).replace(hour=18, minute=0)
    db.add(ApprovalRequest(
        user_id=user.id,
        action_type="orchestrated_plan",
        description=f"Move '{revision.title}' to {new_start:%A at %I:%M %p} to protect interview preparation time.",
        metadata_json=json.dumps({
            "orchestration_id": "orch-demo",
            "event_type": "calendar_conflict",
            "event_payload": {},
            "agent_actions": [{
                "agent": "management",
                "action": "reschedule_event",
                "parameters": {
                    "event_id": revision.id,
                    "new_start": new_start.isoformat(),
                    "new_end": (new_start + (revision.ends_at - revision.starts_at)).isoformat(),
                },
                "rationale": "Study sessions are flexible; interviews are not.",
            }],
        }),
        status="pending",
    ))

    db.flush()
    db.add_all(
        Application(user_id=user.id, opportunity_id=item.id, status=status)
        for item, status in zip(opportunities, ("interview", "submitted", "saved"))
    )
    db.commit()
    seed_emails(db, user, now)
    seed_jobs(db, user, now)
    seed_history(db, user, now)
    db.commit()
    DSAService.ensure_job_applications_and_plans(db, user.id)
