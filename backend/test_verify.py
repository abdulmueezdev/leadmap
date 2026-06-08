import asyncio
import os
from jose import jwt
from uuid import uuid4
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from app.services.places_api import MOCK_PLACES
from app.main import app
import httpx
import json

async def run_db_queries():
    engine = create_async_engine(os.environ["DATABASE_URL"])
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    # 1. alembic upgrade has run, schema exists. But auth.users doesn't exist, we need to create it!
    # Wait, the foreign key points to auth.users.id. We must create the auth schema and users table in the test db.
    async with engine.begin() as conn:
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS auth;"))
        await conn.execute(text("CREATE TABLE IF NOT EXISTS auth.users (id UUID PRIMARY KEY);"))
        
    print("\n--- 20 MOCK PLACES EVIDENCE ---")
    for idx, p in enumerate(MOCK_PLACES, 1):
        print(f"{idx:02d}. {p['name']} | Website: {p['website']}")

    print("\n--- API EVIDENCE (GET & PATCH /v1/settings) ---")
    user_id = str(uuid4())
    # Add dummy user to auth.users
    async with async_session() as db:
        await db.execute(text(f"INSERT INTO auth.users (id) VALUES ('{user_id}')"))
        await db.commit()

    token = jwt.encode(
        {"sub": user_id, "role": "authenticated"},
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256"
    )
    headers = {"Authorization": f"Bearer {token}"}
    
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        # GET request (should seed rules)
        print(">> GET /v1/settings")
        res_get = await client.get("/v1/settings", headers=headers)
        print(f"Status: {res_get.status_code}")
        print(f"Response: {json.dumps(res_get.json(), indent=2)}")

        # PATCH request
        print("\n>> PATCH /v1/settings")
        res_patch = await client.patch("/v1/settings", headers=headers, json={"niche": "plumbers", "google_api_key": "fake_key"})
        print(f"Status: {res_patch.status_code}")
        print(f"Response: {json.dumps(res_patch.json(), indent=2)}")

    print("\n--- DB QUERY EVIDENCE (Rule Set & Rules) ---")
    async with async_session() as db:
        rs_res = await db.execute(text(f"SELECT id, name, is_default FROM rule_sets WHERE user_id = '{user_id}'"))
        rule_set = rs_res.fetchone()
        print(f"Rule Set for user: id={rule_set[0]}, name={rule_set[1]}, is_default={rule_set[2]}")
        
        rules_res = await db.execute(text(f"SELECT name, type, operator, value, weight FROM rules WHERE rule_set_id = '{rule_set[0]}' ORDER BY weight DESC"))
        rules = rules_res.fetchall()
        print(f"Rules Seeded: {len(rules)}")
        for r in rules:
            print(f"  - {r[0]} | {r[1]} | {r[2]} | {r[3]} | weight: {r[4]}")

if __name__ == "__main__":
    asyncio.run(run_db_queries())
