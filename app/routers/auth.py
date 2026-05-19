from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from app.schemas.token import TokenResponse
from app.services.player import PlayerService, get_player_service
from app.security import create_access_token
from app.rate_limiter import RateLimiter

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(RateLimiter(5, 60))])
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    player_service: PlayerService = Depends(get_player_service)
) -> dict:
    """
    OAuth2 compatible token login.
    Accepts standard form-encoded username/email and password fields.
    Returns a signed JWT access token.
    """
    player = await player_service.authenticate(
        username_or_email=form_data.username,
        password=form_data.password,
    )
    if not player:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(subject=str(player.id))
    return {
        "access_token": access_token,
        "token_type": "bearer",
    }
