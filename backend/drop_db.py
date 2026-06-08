import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def main():
    engine = create_async_engine('postgresql+asyncpg://postgres:postgres@localhost:5432/postgres')
    async with engine.begin() as conn:
        await conn.execute(text('DROP SCHEMA public CASCADE;'))
        await conn.execute(text('CREATE SCHEMA public;'))
        await conn.execute(text('DROP SCHEMA IF EXISTS auth CASCADE;'))
        await conn.execute(text('CREATE SCHEMA auth;'))
        await conn.execute(text('CREATE TABLE auth.users (id UUID PRIMARY KEY);'))
    await engine.dispose()

asyncio.run(main())
