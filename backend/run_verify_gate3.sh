export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/postgres"
export REDIS_URL="redis://localhost:6379/0"
export SUPABASE_JWT_SECRET="super-secret-jwt-token-with-at-least-32-characters"
export ENCRYPTION_KEY="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
export MOCK_DATA_MODE="True"

venv/bin/alembic upgrade head

# Start celery in background
venv/bin/celery -A app.tasks.celery_app worker --loglevel=info &
CELERY_PID=$!

# Start uvicorn in background
venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 &
UVICORN_PID=$!
sleep 5

venv/bin/python verify_gate3.py > raw_output.txt 2>&1
cat raw_output.txt | grep -v 'sqlalchemy.engine' | grep -v 'SELECT ' | grep -v 'UPDATE ' | grep -v 'INSERT ' | grep -v 'FROM ' | grep -v 'WHERE ' | grep -v '\[generated' | grep -v '\[cached' | grep -v 'COMMIT' | grep -v 'ROLLBACK' | grep -v 'BEGIN' > clean_output.txt


kill $UVICORN_PID
kill $CELERY_PID
