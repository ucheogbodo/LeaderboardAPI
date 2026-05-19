import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.models.player import Player
from app.services.player import PlayerService, get_player_service
from app.security import decode_access_token

# Specifies the endpoint path from which the client fetches tokens
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_player(
    token: str = Depends(oauth2_scheme),
    player_service: PlayerService = Depends(get_player_service)
) -> Player:
    """
    Decodes the JWT access token from the request Authorization header
    and returns the corresponding Player database ORM object.
    Raises 401 Unauthorized if verification fails or the token expired.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    player_id_str = decode_access_token(token)
    if player_id_str is None:
        raise credentials_exception

    try:
        player_uuid = uuid.UUID(player_id_str)
    except ValueError:
        raise credentials_exception

    try:
        player = await player_service.get_player_by_id(player_uuid)
    except HTTPException as e:
        if e.status_code == status.HTTP_404_NOT_FOUND:
            raise credentials_exception
        raise e

    return player
