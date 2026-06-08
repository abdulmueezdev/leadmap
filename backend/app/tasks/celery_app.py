import os
from celery import Celery
from app.core.config import settings

# Initialize Celery
# If REDIS_URL is not set, default to a localhost instance for local dev
redis_url = settings.REDIS_URL or "redis://localhost:6379/0"

celery_app = Celery(
    "leadmap_tasks",
    broker=redis_url,
    backend=redis_url,
    include=[
        "app.tasks.scan_task",
        "app.tasks.enrich_task"
    ]
)

# Optional configuration, see the application user guide.
celery_app.conf.update(
    task_always_eager=os.environ.get("CELERY_TASK_ALWAYS_EAGER", "False").lower() == "true",
    task_eager_propagates=True,
    result_expires=3600,
    task_serializer='json',
    accept_content=['json'],  # Ignore other content
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1, # Fair distribution
)
