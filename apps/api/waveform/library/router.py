from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User
from waveform.auth.security import current_user
from waveform.catalog.models import Track
from waveform.catalog.serialize import track_response
from waveform.history.models import ListeningEvent
from waveform.history.service import fingerprint
from waveform.library.models import UserTrack

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["library"])

class SaveTrack(BaseModel):
    saved: bool


@router.get("/library")
async def library(request: Request, user: User = Depends(current_user)):
    resources = request.app.state.resources
    async with AsyncSession(resources.database) as session:
        entries = (await session.execute(select(Track, UserTrack.saved_at).join(UserTrack, UserTrack.track_id == Track.id).where(UserTrack.user_id == user.id).order_by(UserTrack.saved_at.desc()))).all()
    return {"tracks": [track_response(track, resources.settings, saved=True, saved_at=saved_at.isoformat()) for track, saved_at in entries], "total": len(entries)}


@router.get("/library/{track_id}")
async def saved(track_id: UUID, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session:
        if await session.get(Track, track_id) is None:
            raise HTTPException(404, "Track not found")
        item = await session.get(UserTrack, (user.id, track_id))
    return {"track_id": str(track_id), "saved": item is not None}


@router.put("/library/{track_id}")
async def save(track_id: UUID, body: SaveTrack, request: Request, user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session, session.begin():
        owner = await session.get(User, user.id, with_for_update=True)
        if await session.get(Track, track_id) is None:
            raise HTTPException(404, "Track not found")
        existing = await session.get(UserTrack, (user.id, track_id))
        changed = body.saved != (existing is not None)
        if body.saved and existing is None:
            session.add(UserTrack(user_id=user.id, track_id=track_id))
            session.add(ListeningEvent(id=uuid4(), user_id=user.id, track_id=track_id, event_type="like", position_ms=0, completion_rate=0, mood_context={}, occurred_at=datetime.now(timezone.utc), payload_hash=fingerprint({"source": "library", "track": str(track_id)})))
        elif not body.saved and existing:
            await session.delete(existing)
        if changed:
            owner.recommendation_version += 1
    return {"track_id": str(track_id), "saved": body.saved, "changed": changed}
