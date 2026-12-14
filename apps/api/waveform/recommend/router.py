import json
import time
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User
from waveform.auth.router import user_response
from waveform.auth.security import current_user
from waveform.history.service import recent_response
from waveform.library.models import Playlist, PlaylistTrack, UserTrack
from waveform.library.playlists import metadata
from waveform.mood.parser import Mood, palette
from waveform.mood.service import MoodInput, parse_input, record_mood
from waveform.recommend.service import load_ranked, recommend

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["recommend"])


@router.post("/aura/play")
async def play(body: MoodInput, request: Request, user: User = Depends(current_user)):
    start = time.perf_counter()
    resources = request.app.state.resources
    limiter = await resources.rate_limiter.check(resources.redis,user.id,"aura")
    parse_start = time.perf_counter()
    mood, provider, degraded = await parse_input(body,resources,user)
    parse_ms = round((time.perf_counter()-parse_start)*1000,2)
    calibration = user.preferences.get("mood_calibration",{"valence":.5,"energy":.5})
    sensitivity = user.preferences.get("ai_sensitivity",.7)
    target = mood.model_copy(update={"valence":mood.valence*sensitivity+calibration["valence"]*(1-sensitivity),"energy":mood.energy*sensitivity+calibration["energy"]*(1-sensitivity)})
    query = body.text.strip() or f"instrumental music energy {target.energy:.2f} positivity {target.valence:.2f} balanced listening"
    ranks,timings = await recommend(resources,user,target,query)
    queue_start = time.perf_counter()
    queue = await load_ranked(resources,ranks)
    colors = palette(target)
    state = {"mood":target.model_dump(mode="json"),"palette":colors,"queue_ids":[item["id"] for item in queue],"updated_at":datetime.now(timezone.utc).isoformat()}
    async with AsyncSession(resources.database) as session, session.begin():
        record = await session.get(User,user.id,with_for_update=True)
        record.current_aura_state = state
        session_id = await record_mood(session,user.id,body,target,provider,degraded,parse_ms)
    try:
        await resources.redis.set(f"user:{user.id}:queue",json.dumps(state),ex=3600)
    except Exception:
        timings["degraded"] = True
    trace = {"request_id":request.state.request_id,"provider":provider,"degraded":degraded or timings["degraded"] or limiter!="redis","rate_limit":limiter,
        "stt":{"duration_ms":body.stt_duration_ms if body.input_source=="voice" else 0,"source":"client_reported" if body.input_source=="voice" else "not_used"},
        "mood_parse_ms":parse_ms,**timings,"queue_ms":round((time.perf_counter()-queue_start)*1000,2),"total_ms":round((time.perf_counter()-start)*1000,2)}
    trace["degraded"] = degraded or timings["degraded"] or limiter!="redis"
    return {"queue":queue,"mood":target.model_dump(mode="json"),"palette":colors,"session_id":str(session_id),"trace":trace,
        "empty_reason":None if queue else "No tracks match this tempo and recent-play filter. Try another mood."}


@router.get("/home")
async def home(request: Request, user: User = Depends(current_user)):
    resources = request.app.state.resources
    if not user.demo_seeded:
        from waveform.auth.demo import PROFILES, ensure_demo_profiles
        if any(profile["email"]==user.email for profile in PROFILES):
            await ensure_demo_profiles(resources)
            async with AsyncSession(resources.database) as session:
                user = await session.get(User,user.id)
    calibration = user.preferences.get("mood_calibration",{"valence":.5,"energy":.5})
    target = Mood(valence=calibration["valence"],energy=calibration["energy"],tempo_range=(45,160),activity="listening",confidence=.5)
    query = "calming peaceful ambient music" if target.energy<.4 else "energetic upbeat electronic music" if target.energy>.65 else "balanced focus music for the day"
    ranks,timings = await recommend(resources,user,target,query)
    recommendations = await load_ranked(resources,ranks)
    recent = await recent_response(resources,user)
    async with AsyncSession(resources.database) as session:
        saved_count = await session.scalar(select(func.count()).select_from(UserTrack).where(UserTrack.user_id==user.id))
        playlists = (await session.execute(select(Playlist,func.count(PlaylistTrack.track_id)).outerjoin(PlaylistTrack,PlaylistTrack.playlist_id==Playlist.id).where(or_(Playlist.user_id==user.id,Playlist.is_curated.is_(True))).group_by(Playlist.id).order_by(Playlist.is_curated.asc(),Playlist.updated_at.desc()).limit(8))).all()
    last = user.current_aura_state
    try:
        cached = await resources.redis.get(f"user:{user.id}:queue")
        if cached:
            cached_state = json.loads(cached)
            if cached_state.get("updated_at") == last.get("updated_at"):
                last = cached_state
    except Exception:
        pass
    last_queue = await load_ranked(resources,[{"track_id":track_id} for track_id in last.get("queue_ids",[])])
    return {"user":user_response(user),"your_tracks_count":saved_count,"recently_played":recent,"recommendations":recommendations,
        "playlists":[metadata(playlist,count) for playlist,count in playlists],"current_mood":last.get("mood"),"current_queue":last_queue,"trace":{**timings,"request_id":request.state.request_id}}
