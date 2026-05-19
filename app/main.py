from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import auth, players, scores


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Lifespan context manager for startup and shutdown execution blocks.
    Manages the lifecycle of the SQLAlchemy database engine pool and Redis.
    """
    # Startup: Initialize Redis pool
    from app.redis import init_redis, close_redis
    try:
        await init_redis(app)
    except Exception as e:
        print(f"Warning: Failed to connect to Redis on startup: {e}")

    yield

    # Shutdown: Dispose engine and close Redis pool
    from app.database import engine
    await engine.dispose()
    await close_redis(app)


def create_app() -> FastAPI:
    """Application factory for configuring and building the FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        description="Production-grade Game Leaderboard & Player Stats REST API",
        version="1.0.0",
        lifespan=lifespan,
        debug=settings.DEBUG,
    )

    # CORS Middleware settings (customizable via settings in production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Safe default for local dev; lock down in prod settings
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include resource-scoped routers
    app.include_router(auth.router)
    app.include_router(players.router)
    app.include_router(scores.router)

    # Service health status endpoint
    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {
            "status": "healthy",
            "environment": settings.ENVIRONMENT,
            "app_name": settings.APP_NAME,
        }

    return app


# Instantiate the FastAPI app object
app = create_app()
