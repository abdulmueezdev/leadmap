#!/bin/bash
cd "$(dirname "$0")"
source .env

echo "=== Step 2: Verify Backend Health ==="
curl -s http://localhost:8000/health
echo
echo

echo "=== Step 4: Test Full User Flow ==="
TOKEN=$(docker compose -f docker-compose.yml exec -T backend-api python3 -c "
import os, uuid
from jose import jwt
from datetime import datetime, timedelta
user_id = str(uuid.uuid4())
secret = os.environ.get('SUPABASE_JWT_SECRET', 'your-jwt-secret-from-supabase-dashboard')
token = jwt.encode(
    {'sub': user_id, 'email': f'test_{user_id}@test.com', 'exp': datetime.now() + timedelta(days=1)},
    secret,
    algorithm='HS256'
)
print(token)
")

echo "1. Health:"
curl -s http://localhost:8000/health
echo

echo "2. Settings GET:"
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/settings | head -n 20
echo

echo "Setting Mock Mode..."
curl -s -X PATCH -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"mock_data_mode":true,"niche":"restaurants","target_city":"Austin, TX"}' http://localhost:8000/v1/settings > /dev/null

echo "3. Mock Scan:"
SCAN_RESP=$(curl -s -X POST -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"query":"restaurants in Austin, TX","city":"Austin","mock_data_mode":true}' http://localhost:8000/v1/scans)
echo "$SCAN_RESP" | head -n 20
echo

SCAN_ID=$(echo "$SCAN_RESP" | python3 -c "import sys, json; print(json.load(sys.stdin).get('data', {}).get('id', ''))")

echo "4. Scan Status (Waiting 15 seconds for mock scan...)"
sleep 15
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/scans/$SCAN_ID | head -n 20
echo

echo "5. Leads List:"
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/leads | head -n 20
echo

LEAD_ID=$(curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/leads | python3 -c "import sys, json; data=json.load(sys.stdin).get('data', []); print(data[0]['id'] if data else '')")

echo "6. Lead Detail ($LEAD_ID):"
if [ -n "$LEAD_ID" ]; then
    curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/leads/$LEAD_ID | head -n 20
else
    echo "No lead ID found."
fi
echo

echo "7. Outreach Draft:"
if [ -n "$LEAD_ID" ]; then
    curl -s -X POST -H "Authorization: Bearer $TOKEN" http://localhost:8000/v1/leads/$LEAD_ID/outreach-draft | head -n 20
else
    echo "No lead ID found."
fi
echo

echo "=== Step 5: Verify Data Integrity ==="
echo "Total places:"
docker exec leadmap-postgres-1 psql -U leadmap -d leadmap -c "SELECT COUNT(*) FROM places;"
echo "Scores >= 50:"
docker exec leadmap-postgres-1 psql -U leadmap -d leadmap -c "SELECT COUNT(*) FROM lead_scores WHERE normalized_score >= 50;"
echo "Top 5 leads:"
docker exec leadmap-postgres-1 psql -U leadmap -d leadmap -c "SELECT name, normalized_score, fired_rules FROM lead_scores JOIN places ON lead_scores.place_id = places.id ORDER BY normalized_score DESC LIMIT 5;"
