#!/bin/bash
export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/postgres"
export REDIS_URL="redis://localhost:6379/0"
export SUPABASE_JWT_SECRET="super-secret-jwt-token-with-at-least-32-characters"
export ENCRYPTION_KEY="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
export MOCK_DATA_MODE="True"

source venv/bin/activate

uvicorn app.main:app --port 8000 &
UVICORN_PID=$!

celery -A app.core.celery_app worker --loglevel=info &
CELERY_PID=$!

sleep 5

python rls_audit_test.py

kill $UVICORN_PID
kill $CELERY_PID
