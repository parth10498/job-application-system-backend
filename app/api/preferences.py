from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.models import Preference, User
from app.schemas.schemas import PreferencesResponse, PreferencesUpdate
from app.services.security import get_current_user

router = APIRouter(prefix="/preferences", tags=["Preferences"])

@router.get("", response_model=PreferencesResponse)
def get_preferences(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(Preference).filter(Preference.user_id == current_user.id).first()
    if not pref:
        pref = Preference(
            user_id=current_user.id,
            locations=["Remote", "Gujarat", "Bengaluru", "Pune", "Hyderabad"],
            roles=["Software Engineer"],
            preferred_states=["Gujarat", "Karnataka", "Maharashtra", "Telangana", "Delhi NCR", "Tamil Nadu"],
            min_score=50,
            daily_limit=10,
            cooldown_days=30,
            mode="auto"
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    elif not pref.preferred_states:
        pref.preferred_states = ["Gujarat", "Karnataka", "Maharashtra", "Telangana", "Delhi NCR", "Tamil Nadu"]
        db.commit()
        db.refresh(pref)
    return pref

@router.put("", response_model=PreferencesResponse)
def update_preferences(
    pref_in: PreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    pref = db.query(Preference).filter(Preference.user_id == current_user.id).first()
    if not pref:
        pref = Preference(user_id=current_user.id)
        db.add(pref)

    pref.locations = pref_in.locations
    pref.roles = pref_in.roles
    pref.preferred_states = pref_in.preferred_states or ["Gujarat", "Karnataka", "Maharashtra", "Telangana", "Delhi NCR", "Tamil Nadu"]
    pref.min_score = pref_in.min_score
    pref.daily_limit = pref_in.daily_limit
    pref.cooldown_days = pref_in.cooldown_days
    pref.mode = pref_in.mode

    db.commit()
    db.refresh(pref)
    return pref
