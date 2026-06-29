#!/bin/bash
set -e

# Navigate to project root
cd "$(dirname "$0")/../"

echo "================================================="
echo "   LeadMap Local Demo E2E Script                 "
echo "================================================="

echo "[1/3] Starting backend services via docker compose..."
if [ ! -f .env ]; then
    echo "Creating .env from backend/.env.example..."
    cp backend/.env.example .env
fi
docker compose -f docker-compose.yml up -d --build

echo "[2/3] Waiting for backend API to be ready..."
# wait for 8000
while ! curl -s http://localhost:8000/health > /dev/null; do
    sleep 2
done
echo "Backend API is up and running!"

echo "[3/3] Triggering mock data pipeline and end-to-end verification..."
docker compose -f docker-compose.yml exec -T backend-api python demo_seed.py

echo "Done! The pipeline has been successfully verified locally."
