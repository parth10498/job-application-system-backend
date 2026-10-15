from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional
from datetime import datetime, date
from app.db import get_db
from app.models.models import Application, Job, User, Preference
from app.schemas.schemas import ApplicationResponse, ApplicationUpdate
from app.services.security import get_current_user

router = APIRouter(prefix="/applications", tags=["Applications"])

@router.get("", response_model=List[ApplicationResponse])
def get_applications(
    route: Optional[str] = Query(None, description="AUTO | MANUAL | SKIP"),
    status: Optional[str] = Query(None, description="applied | notified | manual_done | skipped | failed"),
    search: Optional[str] = Query(None, description="Search application #, company, title, or location"),
    limit: int = 100,
    offset: int = 0,
    page: Optional[int] = Query(None, ge=1),
    page_size: Optional[int] = Query(None, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Application).join(Job).filter(Application.user_id == current_user.id)
    if route:
        query = query.filter(Application.route == route.upper())
    if status:
        query = query.filter(Application.status == status.lower())
    if search:
        s_raw = search.strip()
        s = f"%{s_raw}%"
        search_filters = [
            Job.company.ilike(s),
            Job.title.ilike(s),
            Job.location.ilike(s),
            Job.source.ilike(s),
        ]
        clean_id = s_raw.lstrip("#").lower().replace("app-", "").replace("app", "").strip()
        if clean_id.isdigit():
            search_filters.append(Application.id == int(clean_id))
        query = query.filter(or_(*search_filters))

    # Handle page / page_size or offset / limit
    if page is not None and page_size is not None:
        calc_offset = (page - 1) * page_size
        calc_limit = page_size
    else:
        calc_offset = offset
        calc_limit = limit

    results = query.order_by(Application.created_at.desc()).offset(calc_offset).limit(calc_limit).all()
    return results

@router.get("/manual-queue", response_model=List[ApplicationResponse])
def get_manual_queue(
    search: Optional[str] = Query(None, description="Search application #, company, title, or location"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Fetches jobs waiting for manual user application."""
    query = db.query(Application).join(Job).filter(
        Application.user_id == current_user.id,
        Application.route == "MANUAL",
        Application.status == "notified"
    )
    if search:
        s_raw = search.strip()
        s = f"%{s_raw}%"
        search_filters = [
            Job.company.ilike(s),
            Job.title.ilike(s),
            Job.location.ilike(s),
        ]
        clean_id = s_raw.lstrip("#").lower().replace("app-", "").replace("app", "").strip()
        if clean_id.isdigit():
            search_filters.append(Application.id == int(clean_id))
        query = query.filter(or_(*search_filters))

    items = query.order_by(Application.created_at.desc()).all()
    return items

@router.get("/stats")
def get_application_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Computes real-time metrics for dashboard KPI cards."""
    total = db.query(Application).filter(Application.user_id == current_user.id).count()
    auto_applied = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.route == "AUTO",
        Application.status == "applied"
    ).count()
    manual_pending = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.route == "MANUAL",
        Application.status == "notified"
    ).count()
    manual_done = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.status == "manual_done"
    ).count()
    skipped = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.status == "skipped"
    ).count()

    today_start = datetime.combine(date.today(), datetime.min.time())
    applied_today = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.status.in_(["applied", "manual_done"]),
        Application.created_at >= today_start
    ).count()

    pref = db.query(Preference).filter(Preference.user_id == current_user.id).first()
    daily_limit = pref.daily_limit if pref else 10

    return {
        "total": total,
        "auto_applied": auto_applied,
        "manual_pending": manual_pending,
        "manual_done": manual_done,
        "skipped": skipped,
        "applied_today": applied_today,
        "daily_limit": daily_limit,
        "daily_cap_remaining": max(0, daily_limit - applied_today)
    }

@router.patch("/{app_id}", response_model=ApplicationResponse)
def update_application_status(
    app_id: int,
    update_in: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app_rec = db.query(Application).filter(
        Application.id == app_id,
        Application.user_id == current_user.id
    ).first()

    if not app_rec:
        raise HTTPException(status_code=404, detail="Application record not found.")

    app_rec.status = update_in.status
    if update_in.status in ["applied", "manual_done"] and not app_rec.applied_at:
        app_rec.applied_at = datetime.utcnow()

    db.commit()
    db.refresh(app_rec)
    return app_rec
