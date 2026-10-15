from typing import Optional
from app.services.applicator.base import BaseApplicator
from app.services.applicator.greenhouse import GreenhouseApplicator
from app.services.applicator.lever import LeverApplicator
from app.services.applicator.ashby import AshbyApplicator
from app.services.risk import get_ats_type

def get_applicator_for_url(url: str, dry_run: Optional[bool] = None) -> Optional[BaseApplicator]:
    """Returns the dedicated ATS applicator for a given job URL."""
    ats = get_ats_type(url)
    if ats == "greenhouse":
        return GreenhouseApplicator(dry_run=dry_run)
    elif ats == "lever":
        return LeverApplicator(dry_run=dry_run)
    elif ats == "ashby":
        return AshbyApplicator(dry_run=dry_run)
    return None

__all__ = [
    "BaseApplicator",
    "GreenhouseApplicator",
    "LeverApplicator",
    "AshbyApplicator",
    "get_applicator_for_url"
]
