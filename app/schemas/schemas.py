from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime

# --- Auth Schemas ---
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    email: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class TelegramOTPRequest(BaseModel):
    email: EmailStr
    purpose: str = "login"  # "login" | "reset_password"

class TelegramOTPVerify(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)

class TelegramResetPassword(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)
    new_password: str = Field(..., min_length=6)

class OTPResponse(BaseModel):
    status: str = "success"
    message: str
    expires_in_seconds: int = 300
    telegram_target: Optional[str] = None

# --- CV Schemas ---
class CVEducation(BaseModel):
    institution: str = ""
    degree: str = ""
    field_of_study: Optional[str] = ""
    year: Optional[str] = ""

class CVExperience(BaseModel):
    company: str = ""
    title: str = ""
    duration: Optional[str] = ""
    responsibilities: List[str] = []

class ParsedCVData(BaseModel):
    full_name: Optional[str] = ""
    email: Optional[str] = ""
    phone: Optional[str] = ""
    location: Optional[str] = ""
    summary: Optional[str] = ""
    skills: List[str] = []
    titles: List[str] = []
    experience: List[CVExperience] = []
    education: List[CVEducation] = []

class CVResponse(BaseModel):
    id: int
    user_id: int
    file_path: str
    parsed_json: ParsedCVData
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class CVUpdateParsed(BaseModel):
    parsed_json: ParsedCVData

# --- Preference Schemas ---
class PreferencesBase(BaseModel):
    locations: List[str] = []
    roles: List[str] = []
    preferred_states: List[str] = Field(default_factory=lambda: ["Gujarat", "Karnataka", "Maharashtra", "Telangana", "Delhi NCR", "Tamil Nadu"])
    min_score: int = Field(50, ge=0, le=100)
    daily_limit: int = Field(10, ge=1, le=100)
    cooldown_days: int = Field(30, ge=1, le=365)
    mode: str = Field("auto", pattern="^(auto|approval)$")

class PreferencesUpdate(PreferencesBase):
    pass

class PreferencesResponse(PreferencesBase):
    id: int
    user_id: int
    model_config = ConfigDict(from_attributes=True)

# --- Job Schemas ---
class JobResponse(BaseModel):
    id: int
    source: str
    external_id: Optional[str] = None
    url: str
    company: str
    title: str
    location: str
    description: str
    job_hash: str
    fetched_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Application Schemas ---
class ApplicationResponse(BaseModel):
    id: int
    user_id: int
    job_id: int
    job_hash: str
    route: str          # AUTO | MANUAL | SKIP
    status: str         # applied | notified | manual_done | skipped | failed
    score: int
    cover_letter: Optional[str] = None
    error: Optional[str] = None
    screenshot_path: Optional[str] = None
    applied_at: Optional[datetime] = None
    created_at: datetime
    job: Optional[JobResponse] = None
    model_config = ConfigDict(from_attributes=True)

class ApplicationUpdate(BaseModel):
    status: str = Field(..., pattern="^(applied|notified|manual_done|skipped|failed)$")

# --- Telegram Schemas ---
class TelegramLinkResponse(BaseModel):
    code: str
    bot_url: str
    command: str
    expires_in_seconds: int

class TelegramStatusResponse(BaseModel):
    is_linked: bool
    chat_id: Optional[int] = None
    telegram_user_id: Optional[int] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    is_active: bool = False
    linked_at: Optional[datetime] = None

# --- LLM Matching & Scorer Schemas ---
class JobScoreEvaluation(BaseModel):
    score: int = Field(..., ge=0, le=100, description="Match score from 0 to 100")
    reasoning: str = Field(..., description="Short explanation of why this job matches or doesn't match")
    matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    route_recommendation: Optional[str] = Field(None, description="AUTO, MANUAL, or SKIP")

class CoverLetterData(BaseModel):
    cover_letter: str
    factual_bullet_points: List[str] = Field(default_factory=list)

# --- Scan Request / Response ---
class ScanRunRequest(BaseModel):
    locations: Optional[List[str]] = None
    roles: Optional[List[str]] = None
    limit: Optional[int] = 15

class ScanRunResponse(BaseModel):
    status: str
    jobs_fetched: int
    evaluated: int
    auto_applied: int
    manual_notified: int
    skipped: int
    cooldown_skipped: int
    details: List[Dict[str, Any]] = []
