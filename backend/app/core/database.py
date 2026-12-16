from fastapi import Request
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session, declarative_base
from sqlalchemy.pool import NullPool
import os
from app.core.config import settings

DATABASE_URL = settings.DATABASE_URL
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

engine_options = {
    "echo": settings.ENVIRONMENT == "development",
    "future": True,
    "pool_pre_ping": True,
}
if os.environ.get("LEADMAP_ASYNC_DB_NULL_POOL", "false").lower() == "true":
    # Celery runs each async task in its own event loop. Never reuse asyncpg
    # connections across those loops; NullPool closes each connection with the
    # loop that created it and is safe for concurrent Celery worker threads.
    engine_options["poolclass"] = NullPool
    engine_options["connect_args"] = {"timeout": 5, "command_timeout": 15}

engine = create_async_engine(DATABASE_URL, **engine_options)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()

@event.listens_for(Session, "after_begin")
def _set_transaction_tenant(connection_session, transaction, connection):
    """Set tenant identity transaction-locally for every pooled transaction."""
    user_id = connection_session.info.get("rls_user_id")
    if user_id:
        connection.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )


async def get_db(request: Request):
    async with AsyncSessionLocal() as session:
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            session.info["rls_user_id"] = str(user_id)
        yield session
