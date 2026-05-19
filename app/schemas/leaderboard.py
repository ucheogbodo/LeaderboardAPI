import datetime
import uuid
from pydantic import BaseModel, ConfigDict


class LeaderboardEntry(BaseModel):
    """An individual entry inside a game's leaderboard, including rank and username."""
    rank: int
    player_id: uuid.UUID
    username: str
    score_value: float
    submitted_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class LeaderboardResponse(BaseModel):
    """The full leaderboard response for a specific game."""
    game_id: str
    limit: int
    entries: list[LeaderboardEntry]

    model_config = ConfigDict(from_attributes=True)


class PlayerRankResponse(BaseModel):
    """Response containing a player's dynamic rank in a specific game."""
    player_id: uuid.UUID
    game_id: str
    rank: int

    model_config = ConfigDict(from_attributes=True)
