import uuid
import json
from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.database import get_db
from app.redis import get_redis
from app.models.player import Player
from app.models.score import Score
from app.schemas.leaderboard import LeaderboardEntry, LeaderboardResponse
from app.schemas.score import ScoreCreate


class ScoreService:
    """
    Service class managing database transactions, validation, and analytics for Game Scores.
    Handles high-performance calculations like joins, rank calculations, and Redis caching.
    """
    def __init__(self, db: AsyncSession, redis: Redis | None = None):
        self.db = db
        self.redis = redis

    async def submit_score(self, score_in: ScoreCreate) -> Score:
        """
        Submit a score. Verifies that the player exists before writing to the database.
        Invalidates cached leaderboards for the specific game to ensure instant updates.
        """
        player = await self.db.get(Player, score_in.player_id)
        if not player:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Player with ID {score_in.player_id} not found.",
            )

        score = Score(
            player_id=score_in.player_id,
            game_id=score_in.game_id,
            score_value=score_in.score_value,
        )
        self.db.add(score)
        await self.db.commit()
        await self.db.refresh(score)

        # Invalidate the cache for this game's leaderboard
        if self.redis:
            try:
                pattern = f"leaderboard:{score.game_id}:*"
                keys = await self.redis.keys(pattern)
                if keys:
                    await self.redis.delete(*keys)
            except Exception as e:
                print(f"Warning: Failed to invalidate cache on score submission: {e}")

        return score

    async def get_player_scores(self, player_id: uuid.UUID) -> list[Score]:
        """Fetch score history for a specific player, ordered by submission time (newest first)."""
        player = await self.db.get(Player, player_id)
        if not player:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Player with ID {player_id} not found.",
            )

        stmt = select(Score).where(Score.player_id == player_id).order_by(Score.submitted_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_leaderboard(self, game_id: str, limit: int) -> LeaderboardResponse:
        """
        Get the top scores for a specific game, ranked by:
        1. Highest score first (descending).
        2. Earliest submission first (tiebreaker).
        Queries Redis first and returns the cached result if available.
        Fails back to Postgres database queries on cache miss.
        """
        cache_key = f"leaderboard:{game_id}:limit:{limit}"

        # Try fetching from Redis first
        if self.redis:
            try:
                cached_val = await self.redis.get(cache_key)
                if cached_val:
                    data = json.loads(cached_val)
                    return LeaderboardResponse(**data)
            except Exception as e:
                print(f"Warning: Failed to read from Redis cache: {e}")

        # Cache miss: query the SQL database
        stmt = (
            select(Score, Player.username)
            .join(Player, Score.player_id == Player.id)
            .where(Score.game_id == game_id)
            .order_by(Score.score_value.desc(), Score.submitted_at.asc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)

        entries = []
        for rank, (score, username) in enumerate(result.all(), start=1):
            entries.append(
                LeaderboardEntry(
                    rank=rank,
                    player_id=score.player_id,
                    username=username,
                    score_value=score.score_value,
                    submitted_at=score.submitted_at,
                )
            )

        response_obj = LeaderboardResponse(game_id=game_id, limit=limit, entries=entries)

        # Write back to Redis cache
        if self.redis:
            try:
                # Pydantic v2's model_dump_json serialization automatically handles datetimes/UUIDs
                cached_json = response_obj.model_dump_json()
                await self.redis.set(cache_key, cached_json, ex=300)
            except Exception as e:
                print(f"Warning: Failed to write to Redis cache: {e}")

        return response_obj

    async def get_player_rank(self, player_id: uuid.UUID, game_id: str) -> int | None:
        """
        Calculate a player's rank dynamically inside a game using a SQL Window Function.
        If a player has multiple scores, returns their personal best rank.
        Returns None if the player has no scores for this game.
        """
        # Ensure the player exists
        player = await self.db.get(Player, player_id)
        if not player:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Player with ID {player_id} not found.",
            )

        # Subquery generating virtual rankings for all scores in this game_id
        # ordering by score descending and submission time ascending (tiebreaker)
        subq = (
            select(
                Score.player_id,
                func.rank().over(
                    order_by=(Score.score_value.desc(), Score.submitted_at.asc())
                ).label("rank")
            )
            .where(Score.game_id == game_id)
            .subquery()
        )

        # Retrieve the player's best rank (rank 1 is best)
        stmt = select(subq.c.rank).where(subq.c.player_id == player_id).order_by(subq.c.rank.asc()).limit(1)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()


def get_score_service(
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
) -> ScoreService:
    """Dependency injection helper returning a ScoreService instance."""
    return ScoreService(db, redis)
