from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid5

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.auth.models import User
from waveform.auth.security import current_user
from waveform.catalog.models import Track
from waveform.history.models import EventBatch, ListeningEvent
from waveform.history.service import fingerprint, recent_entries

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["history"])

class PlaybackEvent(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    id: UUID | None = None
    track_id: UUID
    event_type: Literal["play", "skip", "complete", "like"]
    position_ms: int = Field(default=0, ge=0, le=86400000)
    completion_rate: float | None = Field(default=None, ge=0, le=1)
    mood_context: dict[str, float | str | bool | None] = Field(default_factory=dict, max_length=8)
    occurred_at: AwareDatetime | None = None

    @field_validator("mood_context")
    @classmethod
    def context_size(cls, value):
        if set(value) - {'valence', 'energy'}:
            raise ValueError('Mood context accepts only numeric valence and energy; never mood text')
        if any(isinstance(item, bool) or not isinstance(item, (int, float)) or not 0 <= item <= 1 for item in value.values()):
            raise ValueError('Mood context values must be numbers between zero and one')
        return {key:float(item) for key,item in value.items()}

    @field_validator("occurred_at")
    @classmethod
    def not_future(cls, value):
        if value and value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("Event time is too far in the future")
        return value


class EventRequest(BaseModel):
    events: list[PlaybackEvent] = Field(min_length=1, max_length=100)

    @field_validator("events")
    @classmethod
    def unique_ids(cls, value):
        ids = [event.id for event in value if event.id]
        if len(ids) != len(set(ids)):
            raise ValueError("An event ID may appear only once in a batch")
        return value


@router.post("/events")
async def events(body: EventRequest, request: Request, user: User = Depends(current_user), idempotency_key: str = Header(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")):
    resources = request.app.state.resources
    payload_hash = fingerprint(body.model_dump(mode="json"))
    async with AsyncSession(resources.database) as session, session.begin():
        record = await session.get(User, user.id, with_for_update=True)
        previous = await session.get(EventBatch, (user.id, idempotency_key))
        if previous:
            if previous.payload_hash != payload_hash:
                raise HTTPException(409, "This idempotency key was used for a different batch")
            return {**previous.result, "replayed": True}
        tracks = (await session.scalars(select(Track).where(Track.id.in_({event.track_id for event in body.events})))).all()
        by_id = {track.id: track for track in tracks}
        if len(by_id) != len({event.track_id for event in body.events}):
            raise HTTPException(404, "One or more tracks are unavailable")
        accepted, duplicates = 0, 0
        for index, event in enumerate(body.events):
            event_id = event.id or uuid5(user.id, f"event:{idempotency_key}:{index}")
            event_hash = fingerprint(event.model_dump(mode="json"))
            previous_event = await session.get(ListeningEvent, (event_id, user.id))
            if previous_event:
                if previous_event.payload_hash != event_hash:
                    raise HTTPException(409, "This event ID was used with a different payload")
                duplicates += 1
                continue
            duration = by_id[event.track_id].duration_ms
            position = min(duration, event.position_ms)
            completion = event.completion_rate if event.completion_rate is not None else (1.0 if event.event_type == "complete" else position / duration)
            session.add(ListeningEvent(id=event_id, user_id=user.id, track_id=event.track_id, event_type=event.event_type, position_ms=position, completion_rate=completion, mood_context=event.mood_context, occurred_at=event.occurred_at or datetime.now(timezone.utc), payload_hash=event_hash))
            accepted += 1
        if accepted:
            record.recommendation_version += 1
        version = record.recommendation_version
        result = {"accepted": accepted, "duplicates": duplicates}
        session.add(EventBatch(user_id=user.id, idempotency_key=idempotency_key, payload_hash=payload_hash, result=result))
    # Cache updates follow commit. Broker outages never roll back acknowledged history.
    try:
        import json
        recent = await recent_entries(resources, user.id)
        await resources.redis.set(f"user:{user.id}:recent:v{version}", json.dumps(recent), ex=3600)
    except Exception:
        pass
    return {**result, "replayed": False}


@router.get("/history")
async def history(request: Request, limit: int = Query(default=50, ge=1, le=200), user: User = Depends(current_user)):
    async with AsyncSession(request.app.state.resources.database) as session:
        entries = (await session.scalars(select(ListeningEvent).where(ListeningEvent.user_id == user.id).order_by(ListeningEvent.occurred_at.desc()).limit(limit))).all()
    return {"events": [{"id": str(event.id), "track_id": str(event.track_id), "event_type": event.event_type, "position_ms": event.position_ms, "completion_rate": event.completion_rate, "occurred_at": event.occurred_at} for event in entries]}
