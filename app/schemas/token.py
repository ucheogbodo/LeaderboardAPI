from pydantic import BaseModel


class TokenResponse(BaseModel):
    """Schema representing the structure of a successful OAuth2 access token response."""
    access_token: str
    token_type: str


class TokenPayload(BaseModel):
    """Schema representing JWT token claims (subject)."""
    sub: str | None = None
