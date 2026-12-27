import pytest
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app import models  # noqa: F401
from app.api.v1.dependencies import get_current_user_id
from app.db.database import Base, get_db
from app.main import app
from app.models.application import Application
from app.models.dsa_problem import DSAProblem
from app.models.opportunity import Opportunity
from app.models.student_profile import User
from app.services.dsa_service import DSAService


@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionClass = sessionmaker(bind=engine)
    session = SessionClass()

    user = User(email="job_dsa_user@test.com", full_name="Job DSA Student", telegram_name="job_dsa")
    session.add(user)
    session.commit()
    session.refresh(user)

    user_id = user.id
    for company, title in (("Example Search", "Software Engineer Intern"), ("Example Pay", "Data Analyst Intern")):
        opportunity = Opportunity(user_id=user_id, company=company, title=title, description="", source="test")
        session.add(opportunity)
        session.flush()
        session.add(Application(user_id=user_id, opportunity_id=opportunity.id, status="submitted"))
    session.commit()

    def override_get_db():
        db = SessionClass()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user_id] = lambda: user_id

    yield session, user, TestClient(app)

    session.close()
    app.dependency_overrides.clear()


def test_ensure_job_applications_and_plans(test_db):
    db, user, client = test_db

    apps = DSAService.ensure_job_applications_and_plans(db, user.id)
    assert len(apps) == 2

    summary = DSAService.get_job_applications_dsa_summary(db, user.id)
    assert {s["company"] for s in summary} == {"Example Search", "Example Pay"}
    assert all(s["total_planned"] > 0 for s in summary)

    # Asking again must not duplicate the plan.
    assert DSAService.get_job_applications_dsa_summary(db, user.id) == summary


def test_dynamic_dsa_matching_and_completion_percentage(test_db):
    db, user, client = test_db

    # Ensure job applications exist
    apps = DSAService.ensure_job_applications_and_plans(db, user.id)
    application = apps[0]

    # Before adding solved problems, completion should be 0.0%
    plan_before = DSAService.get_job_dsa_plan(db, user.id, application.id)
    assert plan_before["completion_percentage"] == 0.0
    assert plan_before["solved_count"] == 0

    # Add a solved LeetCode problem that matches one in the plan ("Two Sum")
    solved1 = DSAProblem(
        user_id=user.id,
        title="Two Sum",
        topic="Arrays & Hashing",
        difficulty="Easy",
        solved_on=date.today(),
        leetcode_submission_id="sub_twosum_123",
    )
    db.add(solved1)
    db.commit()

    # Re-check plan
    plan_after = DSAService.get_job_dsa_plan(db, user.id, application.id)
    assert plan_after["solved_count"] == 1
    assert plan_after["completion_percentage"] > 0.0
    assert any(p["title"] == "Two Sum" and p["is_solved"] for p in plan_after["solved_problems"])


def test_dsa_job_applications_endpoints(test_db):
    db, user, client = test_db

    # Initialize data
    DSAService.ensure_job_applications_and_plans(db, user.id)

    # Test GET /api/v1/dsa/job-applications
    res = client.get("/api/v1/dsa/job-applications")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 2

    app_id = data[0]["application_id"]

    # Test GET /api/v1/dsa/job-applications/{id}/plan
    plan_res = client.get(f"/api/v1/dsa/job-applications/{app_id}/plan")
    assert plan_res.status_code == 200
    plan_data = plan_res.json()
    assert "planned_problems" in plan_data
    assert "solved_problems" in plan_data
    assert "remaining_problems" in plan_data
    assert "completion_percentage" in plan_data
