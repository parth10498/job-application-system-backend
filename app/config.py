from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "Auto Job Application System"
    API_V1_STR: str = "/api"
    
    # Database
    DATABASE_URL: str = "sqlite:///./jobs.db"
    
    # Redis & Queue
    REDIS_URL: Optional[str] = "redis://localhost:6379/0"
    
    # Security
    JWT_SECRET: str = "supersecretjwtkey_change_me_in_production_1234567890"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # LLM Settings
    LLM_MODEL: str = "gemini/gemini-3.5-flash"  # e.g., "gemini/gemini-3.5-flash", "gemini/gemini-3.1-flash-lite", "groq/llama-3.3-70b-versatile"
    GEMINI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    # Telegram Bot
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_BOT_USERNAME: str = "job_application_system_BOT"
    TELEGRAM_WEBHOOK_SECRET: Optional[str] = "telegram_secret_token_123"
    
    # Aggregator API Keys
    RAPIDAPI_KEY: Optional[str] = None      # JSearch
    ADZUNA_APP_ID: Optional[str] = None
    ADZUNA_APP_KEY: Optional[str] = None
    
    # Embeddings
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    # Default matching & limits
    MIN_SCORE_DEFAULT: int = 50
    DAILY_LIMIT_DEFAULT: int = 10
    COOLDOWN_DAYS_DEFAULT: int = 30
    
    # Automation settings
    PLAYWRIGHT_HEADLESS: bool = True
    PLAYWRIGHT_DRY_RUN: bool = True  # Safety first: dry-run fills forms but does not submit by default
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    SCREENSHOT_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots")

    model_config = SettingsConfigDict(env_file=".env", extra="allow")

settings = Settings()
