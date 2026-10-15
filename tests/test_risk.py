import pytest
from app.services.risk import classify_route, get_ats_type

def test_get_ats_type():
    assert get_ats_type("https://boards.greenhouse.io/figma/jobs/123") == "greenhouse"
    assert get_ats_type("https://jobs.lever.co/company/abc") == "lever"
    assert get_ats_type("https://jobs.ashbyhq.com/startup/xyz") == "ashby"
    assert get_ats_type("https://www.linkedin.com/jobs/view/12345") is None

def test_classify_risky_domains():
    risky_urls = [
        "https://www.linkedin.com/jobs/view/3910293",
        "https://www.indeed.com/viewjob?jk=abc",
        "https://www.naukri.com/job-listings-123",
        "https://www.glassdoor.com/job-listing/abc"
    ]
    for url in risky_urls:
        route = classify_route(url=url, score=95, min_score=75, mode="auto")
        assert route == "MANUAL", f"Expected MANUAL for risky URL {url}, got {route}"

def test_classify_safe_ats_auto():
    safe_urls = [
        "https://boards.greenhouse.io/company/jobs/1",
        "https://jobs.lever.co/company/2",
        "https://jobs.ashbyhq.com/company/3"
    ]
    for url in safe_urls:
        route = classify_route(url=url, score=85, min_score=75, mode="auto")
        assert route == "AUTO", f"Expected AUTO for safe ATS URL {url}, got {route}"

def test_classify_approval_mode_forces_manual():
    url = "https://boards.greenhouse.io/company/jobs/1"
    route = classify_route(url=url, score=90, min_score=70, mode="approval")
    assert route == "MANUAL"

def test_classify_low_score_skips():
    url = "https://boards.greenhouse.io/company/jobs/1"
    route = classify_route(url=url, score=65, min_score=75, mode="auto")
    assert route == "SKIP"
