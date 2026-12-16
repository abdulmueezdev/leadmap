"""Atomic Redis reservation for a bounded website-audit backlog."""

from __future__ import annotations

import time

from redis.asyncio import Redis

from app.core.config import settings

SERIAL_AUDIT_CAPACITY = 1
RESERVATION_KEY = "leadmap:website_audit:reservations"
_RESERVE_SCRIPT = """
local key = KEYS[1]
local user_key = KEYS[2]
local now = tonumber(ARGV[1])
local expires = tonumber(ARGV[2])
local audit_id = ARGV[3]
local user_id = ARGV[4]
local max_items = tonumber(ARGV[5])
local max_user_items = tonumber(ARGV[6])
local expired = redis.call('ZRANGEBYSCORE', key, '-inf', now)
for _, id in ipairs(expired) do redis.call('HDEL', user_key, id) end
redis.call('ZREMRANGEBYSCORE', key, '-inf', now)
if redis.call('ZSCORE', key, audit_id) then return 1 end
if redis.call('ZCARD', key) >= max_items then return 0 end
local members = redis.call('ZRANGE', key, 0, -1)
local user_count = 0
for _, id in ipairs(members) do
  if redis.call('HGET', user_key, id) == user_id then user_count = user_count + 1 end
end
if user_count >= max_user_items then return 0 end
redis.call('ZADD', key, expires, audit_id)
redis.call('HSET', user_key, audit_id, user_id)
redis.call('EXPIRE', key, math.ceil(expires - now + 60))
redis.call('EXPIRE', user_key, math.ceil(expires - now + 60))
return 1
"""
USER_RESERVATION_KEY = f"{RESERVATION_KEY}:users"


def reservation_lifetime_seconds() -> int:
    return max(600, settings.WEBSITE_AUDIT_TIMEOUT_SECONDS * (SERIAL_AUDIT_CAPACITY + 1) + 60)


async def reserve_audit(audit_id: str, user_id: str) -> bool:
    now = int(time.time())
    expires = now + reservation_lifetime_seconds()
    client = Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_timeout=2)
    try:
        result = await client.eval(
            _RESERVE_SCRIPT,
            2,
            RESERVATION_KEY,
            USER_RESERVATION_KEY,
            now,
            expires,
            audit_id,
            user_id,
            SERIAL_AUDIT_CAPACITY,
            settings.WEBSITE_AUDIT_MAX_PER_USER,
        )
        return bool(result)
    finally:
        await client.aclose()


async def release_audit(audit_id: str) -> None:
    client = Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_timeout=2)
    try:
        await client.zrem(RESERVATION_KEY, audit_id)
        await client.hdel(USER_RESERVATION_KEY, audit_id)
    finally:
        await client.aclose()
