from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User

bearer = HTTPBearer(auto_error=False)


def access_token(user_id, settings):
    expires = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_hours)
    issuer = 'waveform-demo' if settings.environment == 'local' else 'waveform'
    return jwt.encode({"sub": str(user_id), "exp": expires, "iss": issuer, "aud": "waveform-api"}, settings.jwt_signing_key.get_secret_value(), algorithm="HS256")


async def current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    if not credentials:
        raise HTTPException(401, "Sign in to continue", headers={"WWW-Authenticate": "Bearer"})
    settings = request.app.state.resources.settings
    try:
        claims = jwt.decode(credentials.credentials, settings.jwt_signing_key.get_secret_value(), algorithms=["HS256"], audience="waveform-api", issuer='waveform-demo' if settings.environment == 'local' else 'waveform', options={"require": ["sub", "exp", "aud", "iss"]})
        user_id = UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Your session is invalid or expired", headers={"WWW-Authenticate": "Bearer"}) from None
    async with AsyncSession(request.app.state.resources.database) as session:
        user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(401, "Your session is no longer available")
    return user
