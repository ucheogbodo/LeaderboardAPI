from fastapi import Request
import redis.asyncio as aioredis
from app.config import settings


async def init_redis(app) -> None:
    """
    Initializes the Redis connection pool using REDIS_URL and attaches it to app.state.
    Bypasses initialization if app.state.redis is already pre-configured (e.g. mocked in tests).
    """
    if not hasattr(app.state, "redis") or app.state.redis is None:
        app.state.redis = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )


async def close_redis(app) -> None:
    """
    Closes the Redis connection pool gracefully on shutdown.
    Only closes if it's an instance of aioredis.Redis (not our FakeRedis mock).
    """
    if hasattr(app.state, "redis") and app.state.redis:
        # Check if it's the real Redis client before closing
        if hasattr(app.state.redis, "close"):
            try:
                await app.state.redis.close()
            except Exception:
                pass


async def get_redis(request: Request) -> aioredis.Redis:
    """
    FastAPI dependency yielding the Redis client instance from the application state.
    """
    if not hasattr(request.app.state, "redis") or request.app.state.redis is None:
        raise RuntimeError("Redis client is not initialized in app state.")
    return request.app.state.redis
