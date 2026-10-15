from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.models import User, Preference
from app.services.security import get_current_user, get_current_user_optional
from app.services.gujarat_companies import GUJARAT_IT_COMPANIES
from app.services.india_companies import (
    INDIA_IT_COMPANIES, 
    INDIAN_TECH_STATES, 
    get_state_priority_rank
)
from app.workers.tasks import run_job_scan_pipeline

router = APIRouter(prefix="/companies", tags=["India & Gujarat IT Companies"])

@router.get("/india")
def get_india_companies(
    state: Optional[str] = Query(None, description="Filter by state: Gujarat, Karnataka, Maharashtra, Telangana, Delhi NCR, Tamil Nadu, etc."),
    city: Optional[str] = Query(None, description="Filter by city: Bengaluru, Pune, Hyderabad, Ahmedabad, Mumbai, Gurugram, Chennai, etc."),
    tech: Optional[str] = Query(None, description="Filter by tech stack: Python, React, Laravel, Node.js, AI/ML, Cloud, etc."),
    search: Optional[str] = Query(None, description="Search company name, state, city, tech focus, or role"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Returns the curated directory of top IT companies across India,
    sorted by the user's state priority preferences with career portals and openings.
    """
    # Fetch user's preferred state ranking if logged in
    user_prioritized_states = None
    if current_user:
        pref = db.query(Preference).filter(Preference.user_id == current_user.id).first()
        if pref and pref.preferred_states:
            user_prioritized_states = pref.preferred_states

    results = []
    q = search.lower().strip() if search else None

    for comp in INDIA_IT_COMPANIES:
        if state and state.lower() != "all" and state.lower() not in comp["state"].lower():
            continue
        if city and city.lower() != "all" and city.lower() not in comp["city"].lower():
            continue
        if tech and tech.lower() != "all" and not any(tech.lower() in t.lower() for t in comp.get("tech_focus", [])):
            continue
        if q:
            matches_name = q in comp["name"].lower()
            matches_state = q in comp["state"].lower()
            matches_city = q in comp["city"].lower()
            matches_tech = any(q in t.lower() for t in comp.get("tech_focus", []))
            matches_roles = any(q in op.get("title", "").lower() or q in op.get("description", "").lower() for op in comp.get("openings", []))
            if not (matches_name or matches_state or matches_city or matches_tech or matches_roles):
                continue
        results.append(comp)

    # Sort results according to user's state priority ranking
    if user_prioritized_states:
        results.sort(
            key=lambda c: get_state_priority_rank(c["state"], user_prioritized_states),
            reverse=True
        )

    return results

@router.get("/india/states")
def get_india_states():
    """Returns available Indian states with company counts and prominent cities."""
    stats = []
    for st in INDIAN_TECH_STATES:
        comps = [c for c in INDIA_IT_COMPANIES if c["state"].lower() == st.lower()]
        cities = list(dict.fromkeys([c["city"] for c in comps]))
        total_openings = sum(len(c.get("openings", [])) for c in comps)
        stats.append({
            "state": st,
            "company_count": len(comps),
            "openings_count": total_openings,
            "cities": cities
        })
    return stats

@router.post("/india/scan")
async def scan_india_companies(
    roles: Optional[List[str]] = None,
    states: Optional[List[str]] = None,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Triggers an all-India discovery scan across IT companies,
    prioritizing the user's preferred state ranking.
    """
    # Fetch user's preferred state ranking if not explicitly passed
    if not states:
        pref = db.query(Preference).filter(Preference.user_id == current_user.id).first()
        if pref and pref.preferred_states:
            states = pref.preferred_states
        else:
            states = INDIAN_TECH_STATES

    result = await run_job_scan_pipeline(
        user_id=current_user.id,
        custom_roles=roles,
        custom_locations=states,
        limit=limit
    )

    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))

    return result

# --- Backwards compatibility for Gujarat routes ---
@router.get("/gujarat")
def get_gujarat_companies(
    city: Optional[str] = Query(None, description="Filter by city: Vadodara, Surat, Ahmedabad, Gandhinagar"),
    tech: Optional[str] = Query(None, description="Filter by tech stack: Laravel, PHP, Python, React, etc."),
    search: Optional[str] = Query(None, description="Search company name, city, tech focus, or role")
):
    """Returns Gujarat IT companies."""
    results = []
    q = search.lower().strip() if search else None
    for comp in GUJARAT_IT_COMPANIES:
        if city and city.lower() not in comp["city"].lower():
            continue
        if tech and not any(tech.lower() in t.lower() for t in comp["tech_focus"]):
            continue
        if q:
            matches_name = q in comp["name"].lower()
            matches_city = q in comp["city"].lower()
            matches_tech = any(q in t.lower() for t in comp.get("tech_focus", []))
            matches_roles = any(q in op.get("title", "").lower() or q in op.get("description", "").lower() for op in comp.get("openings", []))
            if not (matches_name or matches_city or matches_tech or matches_roles):
                continue
        results.append(comp)
    return results

@router.post("/gujarat/scan")
async def scan_gujarat_companies(
    roles: Optional[List[str]] = None,
    cities: Optional[List[str]] = None,
    limit: int = 15,
    current_user: User = Depends(get_current_user)
):
    """Triggers scan for Gujarat companies."""
    locations = cities or ["Gujarat", "Vadodara", "Surat", "Ahmedabad"]
    result = await run_job_scan_pipeline(
        user_id=current_user.id,
        custom_roles=roles,
        custom_locations=locations,
        limit=limit
    )

    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))

    return result
