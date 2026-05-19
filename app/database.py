from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.config import settings

# Create the asynchronous SQLAlchemy engine using our settings configuration
# In production, this points to PostgreSQL (via asyncpg)
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
)

# Establish a session factory that yields AsyncSession instances
async_session_maker = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides an asynchronous database session.
    Automatically handles session lifecycle, closing it when requests finish.
    """
    async with async_session_maker() as session:
        yield session
