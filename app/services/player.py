import uuid
from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.database import get_db
from app.redis import get_redis
from app.models.player import Player
from app.models.score import Score
from app.schemas.player import PlayerCreate, PlayerResponse, PlayerUpdate
from app.security import hash_password, verify_password


class PlayerService:
    """
    Service class managing all database actions and validation for Player profiles.
    Encapsulates database I/O to separate business routing from data persistence,
    and invalidates Redis cache keys during player deletions.
    """
    def __init__(self, db: AsyncSession, redis: Redis | None = None):
        self.db = db
        self.redis = redis

    async def create_player(self, player_in: PlayerCreate) -> Player:
        """Create a player, hashing their password and enforcing uniqueness constraints."""
        # Validate unique email
        email_stmt = select(Player).where(Player.email == player_in.email)
        email_result = await self.db.execute(email_stmt)
        if email_result.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A player with this email already exists.",
            )

        # Validate unique username
        username_stmt = select(Player).where(Player.username == player_in.username)
        username_result = await self.db.execute(username_stmt)
        if username_result.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A player with this username already exists.",
            )

        hashed = hash_password(player_in.password)
        player = Player(
            username=player_in.username,
            email=player_in.email,
            hashed_password=hashed,
        )
        self.db.add(player)
        await self.db.commit()
        await self.db.refresh(player)
        return player

    async def get_player_by_id(self, player_id: uuid.UUID) -> Player:
        """Fetch a single player by UUID. Raises 404 if not found."""
        player = await self.db.get(Player, player_id)
        if not player:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Player with ID {player_id} not found.",
            )
        return player

    async def list_players(self, skip: int, limit: int) -> list[Player]:
        """Fetch a paginated list of players."""
        stmt = select(Player).order_by(Player.created_at).offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_player(self, player_id: uuid.UUID, player_in: PlayerUpdate) -> Player:
        """Apply patch updates to player attributes, checking conflict constraints."""
        player = await self.get_player_by_id(player_id)
        update_data = player_in.model_dump(exclude_unset=True)
        if not update_data:
            return player

        # If password is changing, hash it and set the hashed_password field
        if "password" in update_data:
            update_data["hashed_password"] = hash_password(update_data.pop("password"))

        if "email" in update_data:
            stmt = select(Player).where(Player.email == update_data["email"], Player.id != player_id)
            result = await self.db.execute(stmt)
            if result.scalars().first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A player with this email already exists.",
                )

        if "username" in update_data:
            stmt = select(Player).where(Player.username == update_data["username"], Player.id != player_id)
            result = await self.db.execute(stmt)
            if result.scalars().first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A player with this username already exists.",
                )

        for key, value in update_data.items():
            setattr(player, key, value)

        self.db.add(player)
        await self.db.commit()
        await self.db.refresh(player)
        return player

    async def delete_player(self, player_id: uuid.UUID) -> None:
        """Delete player and cascade delete their scores, invalidating affected leaderboard caches."""
        player = await self.get_player_by_id(player_id)

        # Query all game IDs this player has submitted scores to
        score_stmt = select(Score.game_id).where(Score.player_id == player_id).distinct()
        score_result = await self.db.execute(score_stmt)
        game_ids = score_result.scalars().all()

        # Delete player (triggers DB cascade delete on scores)
        await self.db.delete(player)
        await self.db.commit()

        # Invalidate leaderboard caches for all affected games
        if self.redis and game_ids:
            try:
                for game_id in game_ids:
                    pattern = f"leaderboard:{game_id}:*"
                    keys = await self.redis.keys(pattern)
                    if keys:
                        await self.redis.delete(*keys)
            except Exception as e:
                print(f"Warning: Failed to invalidate cache on player deletion: {e}")

    async def authenticate(self, username_or_email: str, password: str) -> Player | None:
        """
        Authenticate a player using username or email and plaintext password.
        Returns the Player ORM object if authenticated, None otherwise.
        """
        stmt = select(Player).where(
            (Player.email == username_or_email) | (Player.username == username_or_email)
        )
        result = await self.db.execute(stmt)
        player = result.scalars().first()
        if not player:
            return None

        if not verify_password(password, player.hashed_password):
            return None

        return player


def get_player_service(
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis)
) -> PlayerService:
    """Dependency injection helper returning a PlayerService instance."""
    return PlayerService(db, redis)
