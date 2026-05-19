import json
from fastapi import status
from fastapi.testclient import TestClient
from tests.conftest import FakeRedis


def test_leaderboard_caching_and_invalidation(client: TestClient, auth_headers, test_redis: FakeRedis) -> None:
    """
    Tests that:
    1. Fetching the leaderboard caches the result in Redis.
    2. Subsequent calls hit the cache (verified by mocking cache values).
    3. Submitting a new score invalidates the cache (clears Redis keys).
    """
    headers = auth_headers(username="alice", email="alice@example.com")
    player_id = client.get("/players").json()[0]["id"]

    # Submit a score
    client.post(
        "/scores",
        json={"player_id": player_id, "game_id": "caching_game", "score_value": 850.0},
        headers=headers,
    )

    # First fetch (Cache Miss - queries DB, writes cache)
    res1 = client.get("/scores/leaderboard?game_id=caching_game")
    assert res1.status_code == status.HTTP_200_OK
    assert len(res1.json()["entries"]) == 1
    assert res1.json()["entries"][0]["username"] == "alice"

    # Verify key was created in fake redis
    cache_keys = [k for k in test_redis.data.keys() if "leaderboard:caching_game" in k]
    assert len(cache_keys) == 1
    cache_key = cache_keys[0]

    # Inject mock data into fake redis to verify the endpoint is reading from cache
    raw_cached = test_redis.data[cache_key].decode("utf-8")
    cached_data = json.loads(raw_cached)
    # Tamper with the cached username
    cached_data["entries"][0]["username"] = "cached_ghost"
    test_redis.data[cache_key] = json.dumps(cached_data).encode("utf-8")

    # Second fetch (Cache Hit - should read our modified mock cache data)
    res2 = client.get("/scores/leaderboard?game_id=caching_game")
    assert res2.status_code == status.HTTP_200_OK
    assert res2.json()["entries"][0]["username"] == "cached_ghost"  # Proves hit from cache

    # Submit a new score (should invalidate cache)
    client.post(
        "/scores",
        json={"player_id": player_id, "game_id": "caching_game", "score_value": 900.0},
        headers=headers,
    )

    # Verify that the cache keys were deleted on new score submission
    updated_cache_keys = [k for k in test_redis.data.keys() if "leaderboard:caching_game" in k]
    assert len(updated_cache_keys) == 0

    # Third fetch (Cache Miss - queries DB again, should show correct username 'alice')
    res3 = client.get("/scores/leaderboard?game_id=caching_game")
    assert res3.status_code == status.HTTP_200_OK
    # Now there are 2 scores
    assert len(res3.json()["entries"]) == 2
    assert res3.json()["entries"][0]["username"] == "alice"  # Proves cache was re-fetched from DB
    assert res3.json()["entries"][0]["score_value"] == 900.0


def test_login_rate_limiting(client: TestClient) -> None:
    """
    Tests that login endpoints are rate limited.
    Under a limit of 5 requests per minute, the 6th consecutive request must return 429.
    """
    # Create a user
    client.post(
        "/players",
        json={"username": "limiter_user", "email": "limiter@example.com", "password": "password123"},
    )

    # Perform 5 login requests (should proceed and return 200 or 401, depending on username/password)
    for _ in range(5):
        res = client.post(
            "/auth/login",
            data={"username": "limiter_user", "password": "password123"},
        )
        assert res.status_code == status.HTTP_200_OK

    # 6th login request should trigger 429 Too Many Requests
    blocked_res = client.post(
        "/auth/login",
        data={"username": "limiter_user", "password": "password123"},
    )
    assert blocked_res.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert "rate limit exceeded" in blocked_res.json()["detail"].lower()
    assert "Retry-After" in blocked_res.headers
    assert blocked_res.headers["Retry-After"] == "60"
