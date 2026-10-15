import hashlib
import re
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from app.models.models import Application, Job

def normalize_text(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]", "", text.lower())

def normalize_company(text: Optional[str]) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    for suffix in ["incorporated", "inc", "llc", "ltd", "corp", "corporation", "co", "technologies", "tech"]:
        cleaned = re.sub(r"\b" + suffix + r"\b", "", cleaned)
    return re.sub(r"[^a-z0-9]", "", cleaned)

def job_hash(company: str, title: str, location: str) -> str:
    """Computes deterministic hash for company + title + location."""
    c_norm = normalize_text(company)
    t_norm = normalize_text(title)
    l_norm = normalize_text(location)
    return hashlib.sha256(f"{c_norm}|{t_norm}|{l_norm}".encode()).hexdigest()

def already_applied(db: Session, user_id: int, h: str, cooldown_days: int) -> bool:
    """Checks if an application exists for this user and job_hash within cooldown days."""
    cutoff = datetime.utcnow() - timedelta(days=cooldown_days)
    existing = db.query(Application).filter(
        Application.user_id == user_id,
        Application.job_hash == h,
        Application.status.in_(["applied", "notified", "manual_done"]),
        Application.created_at >= cutoff,
    ).first()
    return existing is not None

def already_applied_company_title(db: Session, user_id: int, company: str, title: str, cooldown_days: int) -> bool:
    """Blocks a second application to the same company and title within cooldown even if location/URL differs slightly."""
    cutoff = datetime.utcnow() - timedelta(days=cooldown_days)
    norm_c = normalize_company(company)
    norm_t = normalize_text(title)
    
    # Query past applications for this user within cooldown
    past_apps = db.query(Application).join(Job).filter(
        Application.user_id == user_id,
        Application.status.in_(["applied", "notified", "manual_done"]),
        Application.created_at >= cutoff,
    ).all()
    
    for app in past_apps:
        if app.job:
            app_comp = normalize_company(app.job.company)
            app_title = normalize_text(app.job.title)
            if (app_comp == norm_c or app_comp in norm_c or norm_c in app_comp) and app_title == norm_t:
                return True
    return False
