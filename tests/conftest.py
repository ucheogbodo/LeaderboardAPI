import asyncio
import fnmatch
from collections.abc import AsyncGenerator, Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.base import Base

# Create engine for testing against test.db
test_engine = create_async_engine(
    settings.TEST_DATABASE_URL,
    echo=False,
)

# Test session maker
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


class FakeRedis:
    """
    In-memory mock Redis client representing the async Redis API.
    Enables developer test execution without requiring an active local Redis server.
    """
    def __init__(self):
        self.data = {}
        self.zsets = {}

    def clear(self) -> None:
        """Clear all in-memory keys."""
        self.data.clear()
        self.zsets.clear()

    async def get(self, key: str):
        val = self.data.get(key)
        return val.decode("utf-8") if isinstance(val, bytes) else val

    async def set(self, key: str, value: str, ex: int | None = None):
        self.data[key] = value.encode("utf-8") if isinstance(value, str) else value
        return True

    async def delete(self, *keys: str):
        count = 0
        for key in keys:
            if key in self.data:
                del self.data[key]
                count += 1
            if key in self.zsets:
                del self.zsets[key]
                count += 1
        return count

    async def keys(self, pattern: str):
        matched = []
        for key in list(self.data.keys()) + list(self.zsets.keys()):
            if fnmatch.fnmatch(key, pattern):
                matched.append(key)
        return list(set(matched))

    async def zremrangebyscore(self, key: str, min_score: float, max_score: float):
        if key not in self.zsets:
            return 0
        zset = self.zsets[key]
        to_remove = [member for member, score in zset.items() if min_score <= score <= max_score]
        for member in to_remove:
            del zset[member]
        return len(to_remove)

    async def zcard(self, key: str):
        if key not in self.zsets:
            return 0
        return len(self.zsets[key])

    async def zadd(self, key: str, mapping: dict):
        if key not in self.zsets:
            self.zsets[key] = {}
        zset = self.zsets[key]
        for member, score in mapping.items():
            zset[member] = score
        return len(mapping)

    async def expire(self, key: str, seconds: int):
        return True

    class Pipeline:
        def __init__(self, fake_redis):
            self.fake_redis = fake_redis
            self.commands = []

        def zremrangebyscore(self, key: str, min_score: float, max_score: float):
            self.commands.append(("zremrangebyscore", (key, min_score, max_score)))
            return self

        def zcard(self, key: str):
            self.commands.append(("zcard", (key,)))
            return self

        def zadd(self, key: str, mapping: dict):
            self.commands.append(("zadd", (key, mapping)))
            return self

        def expire(self, key: str, seconds: int):
            self.commands.append(("expire", (key, seconds)))
            return self

        async def execute(self):
            results = []
            for cmd, args in self.commands:
                method = getattr(self.fake_redis, cmd)
                res = await method(*args)
                results.append(res)
            return results

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

    def pipeline(self, transaction: bool = True):
        return self.Pipeline(self)


# Single mock Redis client instance for this module
fake_redis_instance = FakeRedis()


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency override that yields a test database session."""
    async with TestSessionLocal() as session:
        yield session


# Register FastAPI dependency override for get_db
app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_test_db() -> Generator[None, None, None]:
    """
    Fixture that automatically runs before and after each test case.
    Creates and drops tables, and flushes our FakeRedis instance.
    """
    async def create_tables():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def drop_tables():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    # Initialize / clean database tables
    asyncio.run(create_tables())
    # Flush Mock Redis
    fake_redis_instance.clear()
    
    yield
    
    asyncio.run(drop_tables())
    fake_redis_instance.clear()


@pytest.fixture
def client() -> TestClient:
    """
    Fixture that provides a fresh FastAPI TestClient instance.
    Binds our FakeRedis instance directly to app.state.redis.
    """
    app.state.redis = fake_redis_instance
    return TestClient(app)


@pytest.fixture
def auth_headers(client: TestClient):
    """
    Fixture that returns a function to register a player
    and return their Authorization Bearer token header.
    """
    def _get_headers(username: str, email: str, password: str = "password123") -> dict[str, str]:
        # Create player
        client.post(
            "/players",
            json={"username": username, "email": email, "password": password},
        )
        # Authenticate
        login_res = client.post(
            "/auth/login",
            data={"username": username, "password": password},
        )
        token = login_res.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}
    return _get_headers


@pytest.fixture
def test_redis() -> FakeRedis:
    """Fixture to directly inspect the FakeRedis instance within tests."""
    return fake_redis_instance
