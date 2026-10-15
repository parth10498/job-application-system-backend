from urllib.parse import urlparse
from typing import Optional

SAFE_ATS = {"greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "smartrecruiters.com"}
RISKY = {"linkedin.com", "indeed.com", "naukri.com", "glassdoor.com"}

def get_ats_type(url: str) -> Optional[str]:
    """Detects ATS platform from URL host or path."""
    host = urlparse(url).netloc.lower()
    if "greenhouse.io" in host:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    if "ashbyhq.com" in host:
        return "ashby"
    if "workable.com" in host:
        return "workable"
    if "smartrecruiters.com" in host:
        return "smartrecruiters"
    return None

def classify_route(url: str, score: int, min_score: int, mode: str = "auto", has_custom_essays: bool = False) -> str:
    """
    Decides routing:
    - SKIP: score below user's threshold
    - MANUAL: risky job boards (LinkedIn, Indeed, etc.), approval mode, or complex questionnaire
    - AUTO: verified safe public ATS without login/CAPTCHA walls and mode == auto
    """
    if score < min_score:
        return "SKIP"

    host = urlparse(url).netloc.lower()

    # Risky platforms always require manual interaction
    if any(d in host for d in RISKY):
        return "MANUAL"

    # If the user preference mode is set to 'approval', always queue for manual approval
    if mode != "auto":
        return "MANUAL"

    # If the job explicitly requires custom essays not answerable from CV
    if has_custom_essays:
        return "MANUAL"

    # Known safe ATS forms
    if any(d in host for d in SAFE_ATS):
        return "AUTO"

    return "MANUAL"
