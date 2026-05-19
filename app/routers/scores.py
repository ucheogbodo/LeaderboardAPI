import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.models.score import Score
from app.schemas.leaderboard import LeaderboardResponse, PlayerRankResponse
from app.schemas.score import ScoreCreate, ScoreResponse
from app.services.score import ScoreService, get_score_service
from app.dependencies import get_current_player
from app.models.player import Player
from app.rate_limiter import RateLimiter

router = APIRouter(prefix="/scores", tags=["Scores"])


@router.post("", response_model=ScoreResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(RateLimiter(20, 60))])
async def submit_score(
    score_in: ScoreCreate,
    score_service: ScoreService = Depends(get_score_service),
    current_player: Player = Depends(get_current_player)
) -> Score:
    """Submit a game score for the authenticated player."""
    if score_in.player_id != current_player.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to submit a score for another player.",
        )
    return await score_service.submit_score(score_in)


@router.get("/player/{player_id}", response_model=list[ScoreResponse])
async def get_player_scores(
    player_id: uuid.UUID,
    score_service: ScoreService = Depends(get_score_service)
) -> list[Score]:
    """Retrieve score history for a specific player, ordered by submission time (newest first)."""
    return await score_service.get_player_scores(player_id)


@router.get("/leaderboard", response_model=LeaderboardResponse)
async def get_leaderboard(
    game_id: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=100),
    score_service: ScoreService = Depends(get_score_service)
) -> LeaderboardResponse:
    """
    Get the top scores for a specific game, ranked by:
    1. Highest score first (descending).
    2. Earliest submission first (tiebreaker).
    """
    return await score_service.get_leaderboard(game_id=game_id, limit=limit)


@router.get("/player/{player_id}/game/{game_id}/rank", response_model=PlayerRankResponse)
async def get_player_rank(
    player_id: uuid.UUID,
    game_id: str,
    score_service: ScoreService = Depends(get_score_service)
) -> PlayerRankResponse:
    """
    Calculate and return a player's rank in a specific game.
    Raises 404 if the player has no scores for this game.
    """
    rank = await score_service.get_player_rank(player_id=player_id, game_id=game_id)
    if rank is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Player with ID {player_id} has no scores registered for game '{game_id}'.",
        )
    return PlayerRankResponse(player_id=player_id, game_id=game_id, rank=rank)
