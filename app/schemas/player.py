import datetime
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PlayerBase(BaseModel):
    """Base player fields shared across schemas."""
    username: str = Field(..., min_length=3, max_length=50, description="Unique display name")
    email: EmailStr = Field(..., description="Unique email address")


class PlayerCreate(PlayerBase):
    """Schema for validating player creation request body."""
    password: str = Field(..., min_length=8, max_length=100, description="Plaintext password")


class PlayerUpdate(BaseModel):
    """Schema for validating player update (PATCH) request body. All fields optional."""
    username: str | None = Field(None, min_length=3, max_length=50)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=8, max_length=100, description="Optional new plaintext password")


class PlayerResponse(PlayerBase):
    """Schema for serializing player response data. Supports ORM conversion."""
    id: uuid.UUID
    created_at: datetime.datetime

    # Pydantic v2 configuration for mapping database models/dicts to Pydantic models
    model_config = ConfigDict(from_attributes=True)
