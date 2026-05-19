import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.models.player import Player
from app.schemas.player import PlayerCreate, PlayerResponse, PlayerUpdate
from app.services.player import PlayerService, get_player_service
from app.dependencies import get_current_player

router = APIRouter(prefix="/players", tags=["Players"])


@router.post("", response_model=PlayerResponse, status_code=status.HTTP_201_CREATED)
async def create_player(
    player_in: PlayerCreate,
    player_service: PlayerService = Depends(get_player_service)
) -> Player:
    """Create a new player profile."""
    return await player_service.create_player(player_in)


@router.get("/{player_id}", response_model=PlayerResponse)
async def get_player(
    player_id: uuid.UUID,
    player_service: PlayerService = Depends(get_player_service)
) -> Player:
    """Retrieve player profile by ID."""
    return await player_service.get_player_by_id(player_id)


@router.get("", response_model=list[PlayerResponse])
async def list_players(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    player_service: PlayerService = Depends(get_player_service)
) -> list[Player]:
    """List player profiles with pagination, ordered by creation date."""
    return await player_service.list_players(skip=skip, limit=limit)


@router.patch("/{player_id}", response_model=PlayerResponse)
async def update_player(
    player_id: uuid.UUID,
    player_in: PlayerUpdate,
    player_service: PlayerService = Depends(get_player_service),
    current_player: Player = Depends(get_current_player)
) -> Player:
    """Update selective fields of a player profile. Restricted to the profile owner."""
    if current_player.id != player_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update another player's profile.",
        )
    return await player_service.update_player(player_id=player_id, player_in=player_in)


@router.delete("/{player_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_player(
    player_id: uuid.UUID,
    player_service: PlayerService = Depends(get_player_service),
    current_player: Player = Depends(get_current_player)
) -> None:
    """Delete a player profile and cascade delete their score records. Restricted to the profile owner."""
    if current_player.id != player_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete another player's profile.",
        )
    await player_service.delete_player(player_id)
