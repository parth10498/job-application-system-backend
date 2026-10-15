import os
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.db import engine, Base
import app.models.models  # ensure models are imported for table creation
from app.api import auth, cv, preferences, applications, telegram_webhook, scan, companies
from app.services.telegram_polling import start_telegram_polling

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# Create tables
Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    polling_task = None
    if settings.TELEGRAM_BOT_TOKEN:
        polling_task = asyncio.create_task(start_telegram_polling())
    yield
    if polling_task:
        polling_task.cancel()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Automated job application system with intelligent risk routing, dedupe cooldown, Playwright auto-apply, and Telegram notifications.",
    lifespan=lifespan
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static screenshots & uploads serving
os.makedirs(settings.SCREENSHOT_DIR, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/screenshots", StaticFiles(directory=settings.SCREENSHOT_DIR), name="screenshots")
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Mount API routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(cv.router, prefix=settings.API_V1_STR)
app.include_router(preferences.router, prefix=settings.API_V1_STR)
app.include_router(applications.router, prefix=settings.API_V1_STR)
app.include_router(telegram_webhook.router, prefix=settings.API_V1_STR)
app.include_router(scan.router, prefix=settings.API_V1_STR)
app.include_router(companies.router, prefix=settings.API_V1_STR)

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "llm_model": settings.LLM_MODEL,
        "cooldown_days_default": settings.COOLDOWN_DAYS_DEFAULT,
        "dry_run": settings.PLAYWRIGHT_DRY_RUN
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
