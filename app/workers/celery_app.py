import os
import asyncio
from celery import Celery
from app.config import settings

celery_app = Celery(
    "job_application_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

@celery_app.task(name="tasks.run_scheduled_scan")
def run_scheduled_scan_task(user_id: int):
    """Celery worker task calling the async scan pipeline."""
    from app.workers.tasks import run_job_scan_pipeline
    return asyncio.run(run_job_scan_pipeline(user_id))
