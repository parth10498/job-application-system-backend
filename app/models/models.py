from sqlalchemy import Column, Integer, String, BigInteger, Boolean, DateTime, Text, JSON, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from app.db import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    telegram_account = relationship("TelegramAccount", back_populates="user", uselist=False, cascade="all, delete-orphan")
    cvs = relationship("CV", back_populates="user", cascade="all, delete-orphan")
    preference = relationship("Preference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")
    otp_codes = relationship("OTPCode", back_populates="user", cascade="all, delete-orphan")


class TelegramAccount(Base):
    __tablename__ = "telegram_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    chat_id = Column(BigInteger, unique=True, index=True, nullable=True)        # real identifier for sending messages
    telegram_user_id = Column(BigInteger, index=True, nullable=True)            # stable Telegram user id
    username = Column(String(255), nullable=True)                               # optional @handle
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    language_code = Column(String(32), nullable=True)
    link_code = Column(String(64), index=True, nullable=True)
    link_code_expires_at = Column(DateTime, nullable=True)
    linked_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="telegram_account")


class CV(Base):
    __tablename__ = "cvs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String(512), nullable=False)
    raw_text = Column(Text, nullable=False)
    parsed_json = Column(JSON, nullable=False)  # {skills, experience, titles, education, name, contact}
    embedding = Column(JSON, nullable=True)     # list of floats for vector embedding
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="cvs")


class Preference(Base):
    __tablename__ = "preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    locations = Column(JSON, default=list, nullable=False)   # list of strings
    roles = Column(JSON, default=list, nullable=False)       # list of strings
    preferred_states = Column(JSON, default=list, nullable=True) # prioritized state list: ["Gujarat", "Karnataka", "Maharashtra", ...]
    min_score = Column(Integer, default=50, nullable=False)
    daily_limit = Column(Integer, default=10, nullable=False)
    cooldown_days = Column(Integer, default=30, nullable=False)
    mode = Column(String(32), default="auto", nullable=False) # 'auto' | 'approval'

    user = relationship("User", back_populates="preference")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(64), nullable=False)              # greenhouse, lever, ashby, jsearch, adzuna, manual
    external_id = Column(String(255), nullable=True)
    url = Column(String(1024), nullable=False)
    company = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    location = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=True)                  # list of floats
    job_hash = Column(String(64), index=True, nullable=False)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    job_hash = Column(String(64), index=True, nullable=False)
    route = Column(String(32), nullable=False)               # AUTO | MANUAL | SKIP
    status = Column(String(32), default="notified", nullable=False) # applied | notified | manual_done | skipped | failed
    score = Column(Integer, default=0, nullable=False)
    cover_letter = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    screenshot_path = Column(String(512), nullable=True)
    applied_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="applications")
    job = relationship("Job", back_populates="applications")

    __table_args__ = (
        Index("idx_app_user_hash", "user_id", "job_hash"),
        Index("idx_app_user_created", "user_id", "created_at"),
    )


class OTPCode(Base):
    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    code = Column(String(6), index=True, nullable=False)
    purpose = Column(String(32), index=True, nullable=False)  # "login" | "reset_password"
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="otp_codes")

