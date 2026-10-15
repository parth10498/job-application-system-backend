from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.models import User
from app.schemas.schemas import ScanRunRequest, ScanRunResponse
from app.services.security import get_current_user
from app.workers.tasks import run_job_scan_pipeline

router = APIRouter(prefix="/scan", tags=["Scanner"])

@router.post("/run", response_model=ScanRunResponse)
async def trigger_scan(
    scan_in: ScanRunRequest = None,
    current_user: User = Depends(get_current_user)
):
    """
    Triggers job discovery, deduplication, matching, risk routing,
    and application execution for the authenticated user.
    """
    roles = scan_in.roles if scan_in else None
    locations = scan_in.locations if scan_in else None
    limit = scan_in.limit if scan_in and scan_in.limit else 15

    result = await run_job_scan_pipeline(
        user_id=current_user.id,
        custom_roles=roles,
        custom_locations=locations,
        limit=limit
    )

    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))

    return result
