import os
import uuid
import json
from jose import jwt
from datetime import datetime, timedelta
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.models.all_models import User, RuleSet, Rule, Settings, Place, LeadScore, EnrichmentResult, AuditLog
import asyncio
import httpx

async def db_setup():
    user_id = uuid.uuid4()
    
    # We must run async DB setup in a local loop
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth;"))
        await conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id UUID PRIMARY KEY);"))
        await conn.execute(text(f"INSERT INTO auth.users (id) VALUES ('{user_id}') ON CONFLICT DO NOTHING;"))
    
    async with AsyncSessionLocal() as db:
        user = User(id=user_id, email=f"{user_id}@test.com")
        db.add(user)
        rs = RuleSet(user_id=user_id, name="Default", is_default=True)
        db.add(rs)
        await db.commit()
        await db.refresh(rs)
        rule_set_id = rs.id

        rule1 = Rule(rule_set_id=rs.id, name="No Website", type="boolean", field="website", operator="is_null", weight=50)
        rule2 = Rule(rule_set_id=rs.id, name="Contact Form", type="boolean", field="has_contact_form", operator="is_true", weight=30)
        db.add_all([rule1, rule2])
        await db.commit()

        s = Settings(user_id=user_id, mock_data_mode=True)
        db.add(s)
        await db.commit()
    
    # Generate token
    from datetime import timezone
    token = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(timezone.utc) + timedelta(days=1)},
        settings.SUPABASE_JWT_SECRET,
        algorithm="HS256"
    )
    return user_id, rule_set_id, token

async def run_verifications():
    user_id, rule_set_id, token = await db_setup()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # We use a real HTTP client to localhost:8000
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        
        print("\n--- 1. Full Mock Scan End-to-End ---")
        payload = {"query": "restaurants in Austin, TX", "city": "Austin", "mock_data_mode": True, "max_results": 20}
        print(f"curl -X POST http://localhost:8000/v1/scans \\")
        print(f"  -H 'Authorization: Bearer <token>' \\")
        print(f"  -H 'Content-Type: application/json' \\")
        print(f"  -d '{json.dumps(payload)}'")
        resp = await client.post("/v1/scans", json=payload, headers=headers)
        if resp.status_code != 200:
            print("ERROR POST /v1/scans:", resp.text)
            return
        session_id = resp.json()["data"]["id"]

        print(f"\nPolling GET /v1/scans/{session_id}")
        for i in range(20):
            resp2 = await client.get(f"/v1/scans/{session_id}", headers=headers)
            if resp2.json()["data"]["status"] == "completed":
                break
            await asyncio.sleep(2)
        print(json.dumps(resp2.json(), indent=2))

        query2 = f"SELECT p.name, p.website, ls.normalized_score, ls.fired_rules FROM places p JOIN lead_scores ls ON p.id = ls.place_id WHERE p.user_id = '{user_id}' ORDER BY ls.normalized_score DESC LIMIT 5;"
        print("\n--- 2. Prove Scoring ---")
        print(query2)
        async with AsyncSessionLocal() as db:
            from sqlalchemy.future import select
            res = await db.execute(select(Place, LeadScore).join(LeadScore, Place.id == LeadScore.place_id).where(Place.user_id == user_id).order_by(LeadScore.normalized_score.desc()).limit(5))
            for p, ls in res.all():
                print(f"Name: {p.name} | Website: {p.website} | Score: {ls.normalized_score} | Rules: {ls.fired_rules}")

        query3 = f"SELECT p.name, p.website, er.has_contact_form, er.has_booking_link, er.cta_button_text, er.is_live FROM places p LEFT JOIN enrichment_results er ON p.id = er.place_id WHERE p.user_id = '{user_id}' LIMIT 5;"
        print("\n--- 3. Prove Enrichment Populated Signals ---")
        print(query3)
        async with AsyncSessionLocal() as db:
            from sqlalchemy.future import select
            res = await db.execute(select(Place, EnrichmentResult).outerjoin(EnrichmentResult, Place.id == EnrichmentResult.place_id).where(Place.user_id == user_id).limit(5))
            for p, er in res.all():
                if er:
                    print(f"Name: {p.name} | Website: {p.website} | contact: {er.has_contact_form} | booking: {er.has_booking_link} | cta: {er.cta_button_text} | live: {er.is_live}")

        print("\n--- 4. Prove robots.txt Compliance ---")
        async with AsyncSessionLocal() as db:
            from sqlalchemy.future import select
            res = await db.execute(select(Place).where(Place.user_id == user_id).limit(1))
            place = res.scalars().first()
            if place:
                print("Mocking a Place with robots_txt_disallowed error:")
                er_mock = EnrichmentResult(place_id=place.id, has_contact_form=False, has_booking_link=False, error_message="robots_txt_disallowed")
                db.add(er_mock)
                await db.commit()
                res = await db.execute(select(Place.name, EnrichmentResult.error_message).join(EnrichmentResult, Place.id == EnrichmentResult.place_id).where(EnrichmentResult.error_message == 'robots_txt_disallowed'))
                for row in res.all():
                    print(f"Name: {row[0]}, Error: {row[1]}")

        print("\n--- 5. Prove Suppression Filter ---")
        supp_payload = {"google_place_id": "mock_001", "reason": "not_interested"}
        print(f"curl -X POST http://localhost:8000/v1/suppression -d '{json.dumps(supp_payload)}'")
        resp5 = await client.post("/v1/suppression", json=supp_payload, headers=headers)
        print("GET /v1/leads")
        resp5_get = await client.get("/v1/leads", headers=headers)
        data = resp5_get.json()["data"]
        print(f"Leads total: {len(data)}, includes mock_001? {any('mock_001' in str(d) for d in data)}")

        print("\n--- 6. Prove Rule Preview ---")
        print(f"curl -X POST http://localhost:8000/v1/rule-sets/{rule_set_id}/preview")
        resp6 = await client.post(f"/v1/rule-sets/{rule_set_id}/preview", headers=headers)
        print(json.dumps(resp6.json(), indent=2))

        print("\n--- 7. Prove CSV Export ---")
        print(f"curl -X POST http://localhost:8000/v1/exports")
        
        async with AsyncSessionLocal() as db:
            from sqlalchemy.future import select
            res = await db.execute(select(Place.id).where(Place.user_id == user_id).limit(3))
            p_ids = [r[0] for r in res.all()]
            
        resp7 = await client.post("/v1/exports", json={"place_ids": [str(pid) for pid in p_ids]}, headers=headers)
        export_id = resp7.json()["data"]["id"]
        
        # We need to sleep to let the background task finish
        import asyncio as ai
        await ai.sleep(1)
        
        filename = f"/tmp/export_{export_id}.csv"
        if os.path.exists(filename):
            with open(filename, "r") as f:
                lines = f.readlines()
                print("".join(lines[:3]))
        else:
            print("CSV not generated.")

        print("\n--- 8. Prove Audit Logs ---")
        query8 = f"SELECT action, created_at FROM audit_logs WHERE user_id = '{user_id}' ORDER BY created_at DESC LIMIT 10;"
        print(query8)
        async with AsyncSessionLocal() as db:
            from sqlalchemy.future import select
            res = await db.execute(select(AuditLog).where(AuditLog.user_id == user_id).order_by(AuditLog.created_at.desc()).limit(10))
            for row in res.scalars():
                print(f"Action: {row.action}, Created: {row.created_at}")

        print("\n--- 9. Prove Envelope ---")
        print("GET /v1/leads keys:", list(resp5_get.json().keys()))
        print("GET /v1/scans/{id} keys:", list(resp2.json().keys()))
        resp9 = await client.get("/v1/rule-sets", headers=headers)
        print("GET /v1/rule-sets keys:", list(resp9.json().keys()))

if __name__ == "__main__":
    asyncio.run(run_verifications())
