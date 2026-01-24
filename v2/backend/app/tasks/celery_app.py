"""
Daily AI Scholar v2.0 - Celery Application Configuration
"""
from celery import Celery
from celery.schedules import crontab

from app.config import settings

# Create Celery application
celery_app = Celery(
    "knowledge_os",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

# Configure Celery
celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # Timezone
    timezone="Asia/Shanghai",
    enable_utc=True,
    
    # Task execution
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    
    # Result backend
    result_expires=3600 * 24,  # 24 hours
    
    # Task routing
    task_routes={
        "app.tasks.pdf_processor.*": {"queue": "pdf"},
        "app.tasks.knowledge_extractor.*": {"queue": "ai"},
        "app.tasks.briefing_generator.*": {"queue": "ai"},
    },
    
    # Default queue
    task_default_queue="default",
    
    # Scheduled tasks (Celery Beat)
    beat_schedule={
        # Generate daily briefing at 06:00 Beijing time
        "generate-daily-briefing": {
            "task": "app.tasks.briefing_generator.generate_daily_briefing",
            "schedule": crontab(hour=6, minute=0),
            "options": {"queue": "ai"},
        },
        # Send daily email at 07:00 Beijing time
        "send-daily-email": {
            "task": "app.tasks.briefing_generator.send_daily_email",
            "schedule": crontab(hour=7, minute=0),
            "options": {"queue": "default"},
        },
    },
)

# Auto-discover tasks
celery_app.autodiscover_tasks([
    "app.tasks.pdf_processor",
    "app.tasks.knowledge_extractor",
    "app.tasks.briefing_generator",
])
