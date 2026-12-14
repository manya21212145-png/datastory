"""Verify Supabase access tokens sent by the frontend as `Authorization: Bearer <token>`.

The frontend signs users in with Supabase Auth. Every private API route depends on
`get_current_user`, which checks the token signature, expiry and audience and returns
the user's id. Ownership checks then compare that id with the resource's owner_id.
"""

from dataclasses import dataclass, field
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str | None
    # The raw access token, forwarded to Supabase so RLS applies. Never logged.
    token: str = field(default="", repr=False)


@lru_cache
def _jwks_client(supabase_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json")


def decode_token(token: str, settings: Settings) -> dict:
    """Return the verified claims of a Supabase access token, or raise jwt.PyJWTError."""
    options = {"require": ["exp", "sub"]}
    if settings.supabase_jwt_secret:
        # Legacy shared-secret projects
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience,
            options=options,
        )
    if not settings.supabase_url:
        raise jwt.InvalidTokenError("Auth is not configured on the server")
    signing_key = _jwks_client(settings.supabase_url).get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256", "ES256"],
        audience=settings.supabase_jwt_audience,
        options=options,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        claims = decode_token(credentials.credentials, settings)
    except jwt.PyJWTError:
        # Never echo token details back to the client
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    return CurrentUser(id=claims["sub"], email=claims.get("email"), token=credentials.credentials)
