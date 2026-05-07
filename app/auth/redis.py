# app/auth/redis.py
import aioredis  # pragma: no cover
from app.core.config import get_settings  # pragma: no cover

settings = get_settings()  # pragma: no cover

async def get_redis():  # pragma: no cover
    if not hasattr(get_redis, "redis"):
        get_redis.redis = await aioredis.from_url(
            settings.REDIS_URL or "redis://localhost"
        )
    return get_redis.redis

async def add_to_blacklist(jti: str, exp: int):  # pragma: no cover
    """Add a token's JTI to the blacklist"""
    redis = await get_redis()
    await redis.set(f"blacklist:{jti}", "1", ex=exp)

async def is_blacklisted(jti: str) -> bool:  # pragma: no cover
    """Check if a token's JTI is blacklisted"""
    redis = await get_redis()
    return await redis.exists(f"blacklist:{jti}")