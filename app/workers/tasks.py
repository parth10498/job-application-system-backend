import logging
from datetime import datetime, date
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from app.db import SessionLocal
from app.models.models import User, Preference, CV, Job, Application, TelegramAccount
from app.services.dedupe import job_hash, already_applied, already_applied_company_title
from app.services.job_sources import discover_jobs
from app.services.matcher import evaluate_job_match
from app.services.risk import classify_route
from app.services.cover_letter import generate_cover_letter
from app.services.applicator import get_applicator_for_url
from app.services.telegram import notify_auto_applied, notify_manual_apply
from app.schemas.schemas import ParsedCVData

logger = logging.getLogger(__name__)

def count_applied_today(db: Session, user_id: int) -> int:
    """Counts applications submitted or auto-applied today."""
    today_start = datetime.combine(date.today(), datetime.min.time())
    return db.query(Application).filter(
        Application.user_id == user_id,
        Application.status.in_(["applied", "manual_done"]),
        Application.created_at >= today_start
    ).count()

async def run_job_scan_pipeline(user_id: int, custom_roles: List[str] = None, custom_locations: List[str] = None, limit: int = 15) -> Dict[str, Any]:
    """
    Executes the scheduled discovery, dedupe, match, risk classification,
    and application pipeline for a specific user.
    """
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return {"status": "error", "message": f"User {user_id} not found."}

        # 1. Fetch CV
        cv_record = db.query(CV).filter(CV.user_id == user_id).order_by(CV.created_at.desc()).first()
        if not cv_record:
            return {"status": "error", "message": "No CV uploaded. Please upload a CV first."}

        parsed_cv = ParsedCVData.model_validate(cv_record.parsed_json)
        cv_embedding = cv_record.embedding or []

        # 2. Preferences
        pref = db.query(Preference).filter(Preference.user_id == user_id).first()
        min_score = min(pref.min_score, 50) if pref else 50
        daily_limit = pref.daily_limit if pref else 10
        cooldown_days = pref.cooldown_days if pref else 30
        mode = pref.mode if pref else "auto"
        roles = custom_roles or (pref.roles if pref and pref.roles else parsed_cv.titles or ["Software Engineer"])
        locations = custom_locations or (pref.locations if pref and pref.locations else ["Remote", "India"])
        prioritized_states = pref.preferred_states if pref and pref.preferred_states else [
            "Gujarat", "Karnataka", "Maharashtra", "Telangana", "Delhi NCR", "Tamil Nadu"
        ]

        applied_today = count_applied_today(db, user_id)
        daily_cap_remaining = max(0, daily_limit - applied_today)

        # 3. Discover jobs with state priority ordering
        raw_jobs = await discover_jobs(
            roles=roles, 
            locations=locations, 
            limit_per_source=limit,
            prioritized_states=prioritized_states
        )

        summary = {
            "status": "completed",
            "jobs_fetched": len(raw_jobs),
            "evaluated": 0,
            "auto_applied": 0,
            "manual_notified": 0,
            "skipped": 0,
            "cooldown_skipped": 0,
            "details": []
        }

        for j_data in raw_jobs:
            h = j_data["job_hash"]

            # Dedupe & Cooldown Check
            if already_applied(db, user_id, h, cooldown_days):
                summary["cooldown_skipped"] += 1
                continue

            if already_applied_company_title(db, user_id, j_data["company"], j_data["title"], cooldown_days):
                summary["cooldown_skipped"] += 1
                continue

            # Store or retrieve Job in database
            job_obj = db.query(Job).filter(Job.job_hash == h).first()
            if not job_obj:
                job_obj = Job(
                    source=j_data.get("source", "aggregator"),
                    external_id=j_data.get("external_id"),
                    url=j_data["url"],
                    company=j_data["company"],
                    title=j_data["title"],
                    location=j_data["location"],
                    description=j_data["description"],
                    embedding=j_data.get("embedding"),
                    job_hash=h
                )
                db.add(job_obj)
                db.flush()

            # 4. Matching (Stage 1 Cosine + Stage 2 LLM)
            is_candidate, score, reasoning = evaluate_job_match(parsed_cv, cv_embedding, j_data)
            summary["evaluated"] += 1

            # 5. Route Classification
            route = classify_route(job_obj.url, score, min_score, mode=mode)

            # Generate fact-grounded cover letter
            cover_letter = generate_cover_letter(parsed_cv, job_obj.company, job_obj.title, job_obj.description)

            # 6. Execution based on Route
            if route == "SKIP":
                summary["skipped"] += 1
                app_rec = Application(
                    user_id=user_id,
                    job_id=job_obj.id,
                    job_hash=h,
                    route="SKIP",
                    status="skipped",
                    score=score,
                    cover_letter=None,
                    error=reasoning
                )
                db.add(app_rec)
                db.commit()
                summary["details"].append({
                    "job": f"{job_obj.title} at {job_obj.company}",
                    "route": "SKIP",
                    "score": score,
                    "reason": reasoning
                })
                continue

            # Daily cap check before AUTO apply
            can_auto_apply = (route == "AUTO" and daily_cap_remaining > 0)
            if route == "AUTO" and daily_cap_remaining <= 0:
                logger.info(f"Daily cap reached ({daily_limit}). Downgrading to MANUAL queue.")
                route = "MANUAL"

            if route == "AUTO" and can_auto_apply:
                applicator = get_applicator_for_url(job_obj.url)
                if applicator:
                    apply_res = await applicator.apply(
                        url=job_obj.url,
                        cv=parsed_cv,
                        cv_file_path=cv_record.file_path,
                        cover_letter=cover_letter,
                        job_id=job_obj.id
                    )

                    if apply_res["success"]:
                        app_rec = Application(
                            user_id=user_id,
                            job_id=job_obj.id,
                            job_hash=h,
                            route="AUTO",
                            status="applied",
                            score=score,
                            cover_letter=cover_letter,
                            screenshot_path=apply_res.get("screenshot_path"),
                            error=None,
                            applied_at=datetime.utcnow()
                        )
                        db.add(app_rec)
                        db.commit()
                        daily_cap_remaining -= 1
                        summary["auto_applied"] += 1

                        # Send Telegram notification
                        await notify_auto_applied(db, user_id, app_rec)

                        summary["details"].append({
                            "job": f"{job_obj.title} at {job_obj.company}",
                            "route": "AUTO",
                            "score": score,
                            "status": "applied",
                            "confirmation": apply_res.get("confirmation")
                        })
                        continue
                    else:
                        logger.warning(f"Auto-apply failed/downgraded: {apply_res.get('error')}. Downgrading to MANUAL.")
                        route = "MANUAL"
                        downgrade_reason = apply_res.get("error")
                else:
                    route = "MANUAL"
                    downgrade_reason = "No specialized applicator for domain"

            # MANUAL route
            if route == "MANUAL":
                app_rec = Application(
                    user_id=user_id,
                    job_id=job_obj.id,
                    job_hash=h,
                    route="MANUAL",
                    status="notified",
                    score=score,
                    cover_letter=cover_letter,
                    error=reasoning
                )
                db.add(app_rec)
                db.commit()
                summary["manual_notified"] += 1

                # Send Telegram notification with inline action buttons
                await notify_manual_apply(db, user_id, app_rec, reason=reasoning)

                summary["details"].append({
                    "job": f"{job_obj.title} at {job_obj.company}",
                    "route": "MANUAL",
                    "score": score,
                    "status": "notified"
                })

        return summary
    finally:
        db.close()
