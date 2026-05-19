import time
from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis
from app.redis import get_redis


class RateLimiter:
    """
    FastAPI dependency implementing a sliding window rate limiter using Redis Sorted Sets (ZSET).
    Tracks requests per client IP for each route path.
    """
    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window = window_seconds

    async def __call__(
        self,
        request: Request,
        redis: Redis = Depends(get_redis)
    ) -> None:
        """
        Executes the rate limiter check.
        Uses the client's host IP and path as the identifier.
        """
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        key = f"rate_limit:{client_ip}:{path}"

        current_time = time.time()

        # Run multi-command pipeline atomically to minimize network latency
        async with redis.pipeline(transaction=True) as pipe:
            # 1. Clean up stale requests older than the sliding window
            pipe.zremrangebyscore(key, 0, current_time - self.window)
            # 2. Count remaining active requests in the sliding window
            pipe.zcard(key)
            # 3. Record the current request timestamp (use timestamp as value and score)
            member = f"{current_time}"
            pipe.zadd(key, {member: current_time})
            # 4. Refresh TTL on the rate limit key
            pipe.expire(key, self.window)

            results = await pipe.execute()

        # results[1] corresponds to the zcard count before the new zadd member is written
        active_requests = results[1]

        if active_requests >= self.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later.",
                headers={"Retry-After": str(self.window)},
            )
