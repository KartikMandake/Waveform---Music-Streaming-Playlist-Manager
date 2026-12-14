import time
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.auth.models import User
from waveform.auth.security import current_user
from waveform.mood.service import MoodInput, parse_input, record_mood

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["mood"])


@router.post("/mood/parse")
async def parse(body: MoodInput, request: Request, user: User = Depends(current_user)):
    if not body.text.strip():
        raise HTTPException(422, "Enter a mood or listening request")
    resources = request.app.state.resources
    limiter = await resources.rate_limiter.check(resources.redis, user.id, "mood")
    start = time.perf_counter()
    mood, provider, degraded = await parse_input(body, resources, user)
    latency = round((time.perf_counter() - start) * 1000, 2)
    async with AsyncSession(resources.database) as session, session.begin():
        session_id = await record_mood(session, user.id, body, mood, provider, degraded, latency)
    return {"mood": mood.model_dump(mode="json"), "provider":provider,"degraded":degraded or limiter!="redis", "session_id":str(session_id), "trace":{"request_id":request.state.request_id,"mood_parse_ms":latency,"rate_limit":limiter}}
