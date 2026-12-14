import hashlib
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.models import Track
from waveform.catalog.serialize import track_response
from waveform.history.models import ListeningEvent


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


async def recent_entries(resources, user_id, limit=10):
    async with AsyncSession(resources.database) as session:
        events = (await session.scalars(select(ListeningEvent).where(ListeningEvent.user_id == user_id, ListeningEvent.event_type.in_(["play", "skip", "complete"])).order_by(ListeningEvent.occurred_at.desc()).limit(200))).all()
    result, seen = [], set()
    for event in events:
        if event.track_id in seen:
            continue
        seen.add(event.track_id)
        result.append({"track_id": str(event.track_id), "position_ms": 0 if event.event_type == "complete" else event.position_ms, "completed": event.event_type == "complete", "occurred_at": event.occurred_at.isoformat()})
        if len(result) == limit:
            break
    return result


async def recent_response(resources, user, limit=10):
    key = f"user:{user.id}:recent:v{user.recommendation_version}"
    try:
        cached = await resources.redis.get(key)
        entries = json.loads(cached) if cached else None
    except Exception:
        entries = None
    if entries is None:
        entries = await recent_entries(resources, user.id, limit)
        try:
            await resources.redis.set(key, json.dumps(entries), ex=3600)
        except Exception:
            pass
    async with AsyncSession(resources.database) as session:
        records = (await session.scalars(select(Track).where(Track.id.in_([UUID(entry["track_id"]) for entry in entries])))).all() if entries else []
    by_id = {str(track.id): track for track in records}
    return [track_response(by_id[entry["track_id"]], resources.settings, resume_position_ms=entry["position_ms"], completed=entry["completed"], last_played_at=entry["occurred_at"]) for entry in entries if entry["track_id"] in by_id]
