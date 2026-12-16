"""Broker receipt telemetry and a fenced serial website lane."""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from celery.signals import task_received
from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.services.website_intelligence.queue import SERIAL_AUDIT_CAPACITY

AUDIT_TASK = "app.tasks.website_audit_task.run_website_audit"
AUDIT_LOCK = 613287201
LOCK_RETRY_SECONDS = 3


def queue_deadline(created_at):
    # Allow one bounded run per configured backlog position plus dispatch slack.
    return created_at + timedelta(seconds=60 + SERIAL_AUDIT_CAPACITY *
                                  (settings.WEBSITE_AUDIT_TIMEOUT_SECONDS + 15))


def _receipt_key(task_id):
    return f"leadmap:website_audit:received:{task_id}"


@task_received.connect
def record_receipt(request=None, **_):
    if request is None or request.name != AUDIT_TASK:
        return
    # Consumer-side receipt. Best effort and bounded so telemetry cannot stall dispatch.
    try:
        with Redis.from_url(settings.REDIS_URL, socket_timeout=0.2, socket_connect_timeout=0.2) as cache:
            cache.set(_receipt_key(request.id), datetime.utcnow().isoformat(), ex=3600, nx=True)
    except Exception:
        pass


async def broker_receipt(task_id):
    if not task_id:
        return None
    try:
        async with AsyncRedis.from_url(settings.REDIS_URL, decode_responses=True,
                                       socket_timeout=0.2, socket_connect_timeout=0.2) as cache:
            value = await cache.get(_receipt_key(task_id))
            return datetime.fromisoformat(value) if value else None
    except Exception:
        return None


@asynccontextmanager
async def audit_lane():
    """Use a transaction-scoped lock on a dedicated restricted-role connection."""
    async with engine.begin() as connection:
        acquired = await connection.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": AUDIT_LOCK})
        yield acquired
