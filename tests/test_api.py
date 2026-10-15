import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"

def test_auth_and_preferences_flow():
    import uuid
    # 1. Register with unique test email
    unique_id = uuid.uuid4().hex[:8]
    email = f"test_{unique_id}@example.com"
    pwd = "secretpassword123"
    reg_resp = client.post("/api/auth/register", json={"email": email, "password": pwd})
    assert reg_resp.status_code == 200
    token = reg_resp.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get Me
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # 3. Get / Update Preferences
    pref_resp = client.get("/api/preferences", headers=headers)
    assert pref_resp.status_code == 200
    assert pref_resp.json()["min_score"] == 75

    update_resp = client.put(
        "/api/preferences",
        headers=headers,
        json={
            "locations": ["Remote", "London"],
            "roles": ["Python Engineer", "Backend Developer"],
            "min_score": 80,
            "daily_limit": 15,
            "cooldown_days": 45,
            "mode": "auto"
        }
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["min_score"] == 80
    assert "London" in update_resp.json()["locations"]

    # 4. Telegram Link Generation
    link_resp = client.post("/api/telegram/link", headers=headers)
    assert link_resp.status_code == 200
    code = link_resp.json()["code"]
    assert code.startswith("LINK")

    # 5. Simulate Telegram Link
    sim_resp = client.post(f"/api/telegram/simulate-link?code={code}")
    assert sim_resp.status_code == 200

    status_resp = client.get("/api/telegram/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["is_linked"] is True
    assert status_resp.json()["username"].startswith("job_hunter_")

def test_cv_upload_and_scan_pipeline():
    import uuid, io
    unique_id = uuid.uuid4().hex[:8]
    email = f"scan_{unique_id}@example.com"
    pwd = "password123"

    reg_resp = client.post("/api/auth/register", json={"email": email, "password": pwd})
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload test CV text
    cv_content = b"""
Alex Developer
Email: alex.dev@example.com
Phone: (555) 234-5678
Location: San Francisco, CA

SUMMARY:
Results-oriented Senior Python Backend Engineer with 5+ years experience building scalable microservices and APIs.

SKILLS:
Python, FastAPI, PostgreSQL, Redis, Docker, React, REST APIs, Git, Microservices

WORK EXPERIENCE:
Senior Software Engineer at Nexus Cloud (2021 - Present)
- Designed and maintained high-throughput REST APIs using FastAPI and PostgreSQL
- Integrated Redis caching layer reducing database latency by 45%
- Automated testing and CI/CD pipelines with Docker

Software Developer at CodeCraft (2018 - 2021)
- Developed backend services in Python and Django
- Collaborated with frontend engineers on React components

EDUCATION:
B.S. in Computer Science, University of California, Berkeley (2018)
"""
    files = {"file": ("resume.txt", io.BytesIO(cv_content), "text/plain")}
    upload_resp = client.post("/api/cv/upload", headers=headers, files=files)
    assert upload_resp.status_code == 200
    parsed = upload_resp.json()["parsed_json"]
    assert "Python" in parsed["skills"]
    assert len(parsed["skills"]) >= 3

    # Trigger scan pipeline
    scan_resp = client.post("/api/scan/run", headers=headers, json={"limit": 5})
    assert scan_resp.status_code == 200
    res_data = scan_resp.json()
    assert res_data["status"] == "completed"
    assert res_data["jobs_fetched"] > 0
    assert res_data["evaluated"] > 0

    # Verify applications list
    apps_resp = client.get("/api/applications", headers=headers)
    assert apps_resp.status_code == 200
    apps = apps_resp.json()
    assert len(apps) > 0

    # Verify manual queue
    queue_resp = client.get("/api/applications/manual-queue", headers=headers)
    assert queue_resp.status_code == 200

    # Verify stats
    stats_resp = client.get("/api/applications/stats", headers=headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total"] > 0
