from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application Settings using Pydantic Settings (Pydantic v2).
    Loads configuration from environment variables or a local .env file.
    """
    # General API Configuration
    APP_NAME: str = "Leaderboard API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database Configuration (PostgreSQL by default)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/leaderboard"
    TEST_DATABASE_URL: str = "sqlite+aiosqlite:///./test.db"

    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"

    # Security Configuration (Laying groundwork for Stage 5 JWT)
    SECRET_KEY: str = "super_secret_temporary_development_key_change_in_production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Pydantic Configuration Model
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


# Singleton instance of settings to be imported across the application
settings = Settings()
