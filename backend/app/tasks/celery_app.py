import os
from celery import Celery
from app.core.config import settings

# Initialize Celery
# If REDIS_URL is not set, default to a localhost instance for local dev
redis_url = settings.REDIS_URL or "redis://127.0.0.1:56379/0"
visibility_timeout = max(1, int(os.environ.get("LEADMAP_CELERY_VISIBILITY_TIMEOUT", "3600")))

celery_app = Celery(
    "leadmap_tasks",
    broker=redis_url,
    backend=redis_url,
    include=["app.tasks.scan_task", "app.tasks.import_task", "app.tasks.website_audit_task", "app.tasks.qualification_task"]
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
    task_routes={"app.tasks.website_audit_task.run_website_audit": {"queue": "website_audits"}},
    task_annotations={
        "app.tasks.website_audit_task.run_website_audit": {
            "soft_time_limit": max(settings.WEBSITE_AUDIT_TIMEOUT_SECONDS - 10, 10),
            "time_limit": settings.WEBSITE_AUDIT_TIMEOUT_SECONDS + 10,
        }
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    broker_connection_retry_on_startup=True,
    task_soft_time_limit=max(settings.SCAN_TIMEOUT_SECONDS - 30, 30),
    task_time_limit=settings.SCAN_TIMEOUT_SECONDS,
    worker_prefetch_multiplier=1, # Fair distribution
    broker_transport_options={
        "visibility_timeout": visibility_timeout,
        "unacked_restore_interval": 1,
        "unacked_restore_throttle": 1,
    },
    result_backend_transport_options={"visibility_timeout": visibility_timeout},
    visibility_timeout=visibility_timeout,
)
