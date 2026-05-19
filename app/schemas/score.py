import datetime
import uuid
from pydantic import BaseModel, ConfigDict, Field


class ScoreBase(BaseModel):
    """Base score fields shared across schemas."""
    game_id: str = Field(..., min_length=1, max_length=100, description="Identifier of the game")
    score_value: float = Field(..., ge=0.0, description="Non-negative numerical score")


class ScoreCreate(ScoreBase):
    """Schema for validating score submission request body."""
    player_id: uuid.UUID = Field(..., description="ID of the player submitting the score")


class ScoreResponse(ScoreBase):
    """Schema for serializing score response data. Supports ORM conversion."""
    id: uuid.UUID
    player_id: uuid.UUID
    submitted_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
