import asyncio
import os
from jose import jwt
from uuid import uuid4
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from app.main import app
import httpx
import json

async def run_tests():
    engine = create_async_engine(os.environ["DATABASE_URL"])
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with engine.begin() as conn:
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth;"))
        await conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id UUID PRIMARY KEY);"))
        
    user_id = str(uuid4())
    async with async_session() as db:
        await db.execute(text(f"INSERT INTO auth.users (id) VALUES ('{user_id}')"))
        await db.commit()
        
    token = jwt.encode(
        {"sub": user_id, "role": "authenticated"},
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256"
    )
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000") as client:
        
        # We need settings first to be seeded so scans don't fail
        await client.get("/v1/settings", headers=headers)
        
        print("\n--- 6. API Endpoints (Scans & Leads) ---")
        scan_payload = {"niche": "restaurants", "city": "Austin, TX"}
        print(f"curl -s -X POST http://localhost:8000/v1/scans -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(scan_payload)}'")
        res = await client.post("/v1/scans", headers=headers, json=scan_payload)
        print(json.dumps(res.json(), indent=2))
        
        print(f"\ncurl -s -X GET http://localhost:8000/v1/leads -H 'Authorization: Bearer <TOKEN>'")
        res = await client.get("/v1/leads", headers=headers)
        print(json.dumps(res.json(), indent=2))

        print("\n--- 7. API Endpoints (Rules & Organization) ---")
        rule_set_payload = {"name": "Custom Restaurant Rules", "niche": "restaurants", "is_default": False}
        print(f"curl -s -X POST http://localhost:8000/v1/rule-sets -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(rule_set_payload)}'")
        res = await client.post("/v1/rule-sets", headers=headers, json=rule_set_payload)
        rule_set = res.json()
        print(json.dumps(rule_set, indent=2))
        rule_set_id = rule_set.get("id")

        if rule_set_id:
            rule_payload = {"name": "Must Have Menu", "rule_type": "boolean", "field": "website", "operator": "not_null", "weight": 30}
            print(f"\ncurl -s -X POST http://localhost:8000/v1/rule-sets/{rule_set_id}/rules -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(rule_payload)}'")
            res = await client.post(f"/v1/rule-sets/{rule_set_id}/rules", headers=headers, json=rule_payload)
            print(json.dumps(res.json(), indent=2))

        suppression_payload = {"google_place_id": "ChIJ_dummy123", "reason": "competitor"}
        print(f"\ncurl -s -X POST http://localhost:8000/v1/suppression -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(suppression_payload)}'")
        res = await client.post("/v1/suppression", headers=headers, json=suppression_payload)
        print(json.dumps(res.json(), indent=2))

        campaign_payload = {"name": "Summer Blast", "niche": "restaurants", "city": "Austin"}
        print(f"\ncurl -s -X POST http://localhost:8000/v1/campaigns -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(campaign_payload)}'")
        res = await client.post("/v1/campaigns", headers=headers, json=campaign_payload)
        print(json.dumps(res.json(), indent=2))
        
        print("\n--- 8. Export & Auditing ---")
        export_payload = {"format": "csv", "filters": {}}
        print(f"curl -s -X POST http://localhost:8000/v1/exports -H 'Authorization: Bearer <TOKEN>' -H 'Content-Type: application/json' -d '{json.dumps(export_payload)}'")
        res = await client.post("/v1/exports", headers=headers, json=export_payload)
        print(json.dumps(res.json(), indent=2))

if __name__ == "__main__":
    asyncio.run(run_tests())
