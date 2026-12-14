from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError
import json

from waveform.auth.models import User
from waveform.auth.security import access_token, current_user

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["auth"])

class OIDCStart(BaseModel):
    challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    state: str = Field(pattern=r"^[A-Za-z0-9_-]{32,128}$")
    nonce: str = Field(pattern=r"^[A-Za-z0-9_-]{32,128}$")

class OIDCExchange(BaseModel):
    code: str = Field(min_length=1, max_length=4096)
    verifier: str = Field(pattern=r"^[A-Za-z0-9._~-]{43,128}$")
    nonce: str = Field(pattern=r"^[A-Za-z0-9_-]{32,128}$")


async def oidc_resources(request):
    resources = request.app.state.resources
    if not resources.settings.oidc_issuer or not resources.settings.oidc_client_id:
        raise HTTPException(404, 'Public sign-in is not configured')
    await resources.rate_limiter.check(resources.redis, request.client.host if request.client else 'unknown', 'auth')
    return resources


@router.post('/auth/oidc/start')
async def oidc_start(body: OIDCStart, request: Request):
    resources = await oidc_resources(request)
    return {'authorization_url': await resources.oidc.authorize(body.challenge, body.state, body.nonce)}


@router.post('/auth/oidc/exchange')
async def oidc_exchange(body: OIDCExchange, request: Request):
    resources = await oidc_resources(request)
    claims = await resources.oidc.exchange(body.code, body.verifier, body.nonce)
    try:
        email = Login(email=claims['email']).email
    except ValidationError:
        raise HTTPException(401, 'Sign-in provider returned an invalid email address') from None
    user_id = uuid5(NAMESPACE_URL, json.dumps([claims['iss'], claims['sub']], separators=(',', ':')))
    try:
        async with AsyncSession(resources.database) as session, session.begin():
            # Never link a local/other-provider identity merely because its email matches.
            await session.execute(insert(User).values(id=user_id, email=email, current_aura_state={},
                preferences=Preferences().model_dump(), recommendation_version=0).on_conflict_do_nothing(index_elements=[User.id]))
            user = await session.get(User, user_id)
            result = user_response(user)
    except IntegrityError:
        raise HTTPException(409, 'This email belongs to another identity. Contact the app operator to resolve it.') from None
    return {'access_token': access_token(user_id, resources.settings), 'token_type': 'bearer', 'user': result}

class Login(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]

class Calibration(BaseModel):
    valence: float = Field(default=.5, ge=0, le=1)
    energy: float = Field(default=.5, ge=0, le=1)

class Preferences(BaseModel):
    audio_quality: Literal["auto", "96", "192"] = "auto"
    ai_sensitivity: float = Field(default=.7, ge=0, le=1)
    mood_calibration: Calibration = Field(default_factory=Calibration)


def user_response(user):
    return {"id": str(user.id), "email": user.email, "preferences": Preferences.model_validate(user.preferences).model_dump()}


@router.post("/auth/login")
async def login(body: Login, request: Request):
    resources = request.app.state.resources
    if resources.settings.environment != "local":
        raise HTTPException(403, "Email-only login is available only in the local demo")
    from waveform.auth.demo import PROFILES, ensure_demo_profiles
    if any(profile["email"]==body.email for profile in PROFILES):
        await ensure_demo_profiles(resources)
    user_id = uuid5(NAMESPACE_URL, f"waveform:user:{body.email}")
    async with AsyncSession(resources.database) as session, session.begin():
        await session.execute(insert(User).values(id=user_id, email=body.email, current_aura_state={}, preferences=Preferences().model_dump(), recommendation_version=0).on_conflict_do_nothing(index_elements=[User.email]))
        user = await session.get(User, user_id)
        result = user_response(user)
    return {"access_token": access_token(user_id, resources.settings), "token_type": "bearer", "user": result}


@router.get("/me")
async def me(user: User = Depends(current_user)):
    return user_response(user)


@router.get("/app/config")
async def app_config(request: Request):
    settings=request.app.state.resources.settings
    return {"auth_mode":"local_demo" if settings.environment=="local" else "oidc",
        "mood_processing":"optional_remote" if settings.gemini_api_key.get_secret_value() else "local",
        "mood_consent_required":True,"audio_quality_options":["auto","96","192"]}


@router.get("/auth/demo-users")
async def demo_users(request: Request):
    if request.app.state.resources.settings.environment!="local":
        return {"users":[]}
    return {"users":[{"email":"calm@waveform.local","label":"Calm listener"},{"email":"energy@waveform.local","label":"High-energy listener"}]}


@router.put("/me/preferences")
async def preferences(body: Preferences, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        record = await session.get(User, user.id, with_for_update=True)
        record.preferences = body.model_dump()
        record.recommendation_version += 1
    return body.model_dump()


@router.delete("/me/mood-data",status_code=204)
async def delete_mood_data(request: Request,user: User = Depends(current_user)):
    from waveform.mood.models import MoodSession
    from waveform.history.models import ListeningEvent
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        record=await session.get(User,user.id,with_for_update=True)
        await session.execute(delete(MoodSession).where(MoodSession.user_id==user.id))
        await session.execute(update(ListeningEvent).where(ListeningEvent.user_id==user.id, ListeningEvent.mood_context != {}).values(mood_context={}))
        record.current_aura_state={}
        record.recommendation_version += 1
    try: await request.app.state.resources.redis.delete(f"user:{user.id}:queue")
    except Exception: pass
