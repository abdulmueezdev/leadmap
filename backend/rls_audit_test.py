import os
import uuid
import json
import asyncio
import httpx
from jose import jwt
from datetime import datetime, timedelta
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.models.all_models import User, RuleSet, Settings, Place

async def run_rls_audit():
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth;"))
        await conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id UUID PRIMARY KEY);"))
        await conn.execute(text(f"INSERT INTO auth.users (id) VALUES ('{user_a_id}') ON CONFLICT DO NOTHING;"))
        await conn.execute(text(f"INSERT INTO auth.users (id) VALUES ('{user_b_id}') ON CONFLICT DO NOTHING;"))
    
    async with AsyncSessionLocal() as db:
        from app.models.all_models import Rule
        user_a = User(id=user_a_id, email=f"{user_a_id}@test.com")
        rs_a = RuleSet(user_id=user_a_id, name="Default A", is_default=True)
        s_a = Settings(user_id=user_a_id, mock_data_mode=True)
        
        user_b = User(id=user_b_id, email=f"{user_b_id}@test.com")
        rs_b = RuleSet(user_id=user_b_id, name="Default B", is_default=True)
        s_b = Settings(user_id=user_b_id, mock_data_mode=True)
        
        db.add_all([user_a, rs_a, s_a, user_b, rs_b, s_b])
        await db.commit()
    
    token_a = jwt.encode(
        {"sub": str(user_a_id), "exp": datetime.now() + timedelta(days=1)},
        settings.SUPABASE_JWT_SECRET,
        algorithm="HS256"
    )
    token_b = jwt.encode(
        {"sub": str(user_b_id), "exp": datetime.now() + timedelta(days=1)},
        settings.SUPABASE_JWT_SECRET,
        algorithm="HS256"
    )
    
    headers_a = {"Authorization": f"Bearer {token_a}", "Content-Type": "application/json"}
    headers_b = {"Authorization": f"Bearer {token_b}", "Content-Type": "application/json"}

    print("=== Supabase RLS Audit ===")
    
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        # User A runs a scan
        scan_payload = {"query": "dentists", "city": "Austin, TX", "mock_data_mode": True, "max_results": 2}
        print(f"User A starting scan...")
        resp = await client.post("/v1/scans", json=scan_payload, headers=headers_a)
        session_id = resp.json()["data"]["id"]
        
        for i in range(10):
            r2 = await client.get(f"/v1/scans/{session_id}", headers=headers_a)
            status = r2.json()["data"]["status"]
            if status == "completed":
                break
            await asyncio.sleep(2)
        
        # User A retrieves leads
        leads_resp = await client.get("/v1/leads", headers=headers_a)
        leads_a = leads_resp.json()["data"]
        print(f"User A retrieved {len(leads_a)} leads.")
        lead_id = leads_a[0]["id"] if leads_a else None
        
        # User B attempts to access User A's data
        print(f"\nUser B attempting to access User A's scan ({session_id})...")
        r_b_scan = await client.get(f"/v1/scans/{session_id}", headers=headers_b)
        print(f"Response: {r_b_scan.status_code}")
        
        print("\nUser B attempting to access all leads...")
        r_b_leads = await client.get("/v1/leads", headers=headers_b)
        leads_b = r_b_leads.json()["data"]
        print(f"User B retrieved {len(leads_b)} leads. (Should be 0)")
        
        if lead_id:
            print(f"\nUser B attempting to access User A's specific lead ({lead_id})...")
            r_b_lead = await client.get(f"/v1/leads/{lead_id}", headers=headers_b)
            print(f"Response: {r_b_lead.status_code}")
            
if __name__ == "__main__":
    asyncio.run(run_rls_audit())
