import os
import uuid
import asyncio
import httpx
from jose import jwt
from datetime import datetime, timedelta

def run_demo():
    jwt_secret = os.environ.get("SUPABASE_JWT_SECRET")
    if not jwt_secret:
        raise RuntimeError("Set SUPABASE_JWT_SECRET for the local demo environment")
    user_id = str(uuid.uuid4())
    
    # Generate token
    token = jwt.encode(
        {"sub": user_id, "email": f"demo_{user_id}@test.com", "exp": datetime.now() + timedelta(days=1)},
        jwt_secret,
        algorithm="HS256"
    )
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    
    async def _run():
        async with httpx.AsyncClient(base_url="http://localhost:8000", timeout=60.0) as client:
            print("1. Initializing User & Settings...")
            r = await client.get("/v1/settings", headers=headers)
            
            print("2. Enabling Mock Mode and Seeding Default Rules...")
            r = await client.patch("/v1/settings", json={"mock_data_mode": True, "niche": "restaurants", "target_city": "Austin, TX"}, headers=headers)
            
            print("3. Triggering Discovery Scan...")
            scan_payload = {"query": "restaurants in Austin, TX", "city": "Austin", "mock_data_mode": True, "max_results": 20}
            resp = await client.post("/v1/scans", json=scan_payload, headers=headers)
            if resp.status_code != 200:
                print(f"Failed to start scan: {resp.text}")
                return
                
            session_id = resp.json()["data"]["id"]
            
            print(f"Scan started (ID: {session_id}). Waiting for completion...")
            for i in range(30):
                r2 = await client.get(f"/v1/scans/{session_id}", headers=headers)
                data = r2.json()["data"]
                status = data["status"]
                print(f"   Status: {status} | Fetched: {data['places_fetched']} | Scored: {data['places_scored']}")
                if status == "completed" or status == "failed":
                    break
                await asyncio.sleep(2)
                
            print("\n4. Fetching Leads Summary...")
            r3 = await client.get("/v1/leads", headers=headers)
            leads = r3.json()["data"]
            
            print("\n=== E2E PIPELINE SUMMARY ===")
            print(f"Total Leads Generated: {len(leads)}")
            
            high = sum(1 for l in leads if l.get('score') and l['score'].get('normalized_score', 0) >= 70)
            med = sum(1 for l in leads if l.get('score') and 40 <= l['score'].get('normalized_score', 0) < 70)
            low = sum(1 for l in leads if l.get('score') and l['score'].get('normalized_score', 0) < 40)
            print(f"Scores Distribution -> High Intent: {high}, Medium: {med}, Low: {low}")
            
            drafts = sum(1 for l in leads if l.get('outreach_drafts'))
            print(f"Outreach Drafts Generated: {drafts}")
            print("============================\n")
            
            if len(leads) == 20:
                print("✅ Confirmed 20 mock places generated")
            else:
                print(f"❌ Did not generate 20 places (got {len(leads)})")
                
            # Verify rules
            r4 = await client.get("/v1/rulesets", headers=headers)
            rulesets = r4.json()["data"]
            default_rules = next((rs for rs in rulesets if rs["is_default"]), None)
            if default_rules and len(default_rules.get("rules", [])) == 7:
                print("✅ Confirmed 7 default rules seeded")
            else:
                count = len(default_rules.get("rules", [])) if default_rules else 0
                print(f"❌ Default rules missing or incorrect count: {count}")
                
            if high > 0 and low > 0:
                print("✅ Confirmed scoring produces varied results")
            else:
                print("❌ Scoring did not produce varied results")
                
            if drafts > 0:
                print("✅ Confirmed outreach drafts generated correctly")
            else:
                print("❌ Outreach drafts failed")

    asyncio.run(_run())

if __name__ == "__main__":
    run_demo()
