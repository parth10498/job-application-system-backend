import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.models.models import User, Job, Application
from app.services.dedupe import job_hash, already_applied, already_applied_company_title

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    yield db
    db.close()

def test_job_hash_normalization():
    h1 = job_hash("Google, LLC", "Senior Software Engineer", "Mountain View, CA")
    h2 = job_hash("google llc", "senior software engineer", "mountain view ca")
    assert h1 == h2
    assert len(h1) == 64

def test_already_applied_cooldown(test_db):
    user = User(email="test@example.com", password_hash="fakehash")
    test_db.add(user)
    test_db.commit()

    h = job_hash("Acme Corp", "Backend Dev", "Remote")
    job = Job(
        source="greenhouse",
        url="https://boards.greenhouse.io/acme/jobs/1",
        company="Acme Corp",
        title="Backend Dev",
        location="Remote",
        description="Python backend",
        job_hash=h
    )
    test_db.add(job)
    test_db.commit()

    # Before application exists
    assert not already_applied(test_db, user.id, h, cooldown_days=30)

    # Add application within cooldown
    app = Application(
        user_id=user.id,
        job_id=job.id,
        job_hash=h,
        route="AUTO",
        status="applied",
        score=85,
        created_at=datetime.utcnow() - timedelta(days=5)
    )
    test_db.add(app)
    test_db.commit()

    # Now already applied should return True
    assert already_applied(test_db, user.id, h, cooldown_days=30)
    # If cooldown is 3 days, it should return False
    assert not already_applied(test_db, user.id, h, cooldown_days=3)

def test_already_applied_company_title(test_db):
    user = User(email="applicant2@example.com", password_hash="fake")
    test_db.add(user)
    test_db.commit()

    h1 = job_hash("Stripe", "Staff Engineer", "San Francisco")
    job1 = Job(
        source="lever",
        url="https://jobs.lever.co/stripe/1",
        company="Stripe",
        title="Staff Engineer",
        location="San Francisco",
        description="Engineering role",
        job_hash=h1
    )
    test_db.add(job1)
    test_db.commit()

    app = Application(
        user_id=user.id,
        job_id=job1.id,
        job_hash=h1,
        route="AUTO",
        status="applied",
        score=90,
        created_at=datetime.utcnow()
    )
    test_db.add(app)
    test_db.commit()

    # Same company and title even if location is 'Remote'
    assert already_applied_company_title(test_db, user.id, "Stripe Inc", "Staff Engineer", cooldown_days=30)
    # Different title
    assert not already_applied_company_title(test_db, user.id, "Stripe", "Junior Engineer", cooldown_days=30)
