from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.mood.models import MoodSession
from waveform.mood.parser import Mood


class MoodInput(BaseModel):
    text: str = Field(default="", max_length=500)
    consent: bool = False
    input_source: Literal["typed", "voice"] = "typed"
    stt_duration_ms: float | None = Field(default=None, ge=0, le=60000, allow_inf_nan=False)


async def parse_input(body, resources, user):
    if body.text.strip():
        if not body.consent:
            raise HTTPException(403, "Confirm mood personalization before interpreting your words")
        return await resources.mood_parser.parse(body.text.strip())
    calibration = user.preferences.get("mood_calibration", {"valence":.5,"energy":.5})
    return Mood(valence=calibration["valence"], energy=calibration["energy"], tempo_range=(45,160), activity="listening", confidence=.5), "preferences", False


async def record_mood(session, user_id, body, mood, provider, degraded, elapsed_ms):
    # No raw audio is accepted/stored. This write-time prune supplements the
    # independent periodic retention sweep running in the API lifecycle.
    await session.execute(delete(MoodSession).where(MoodSession.user_id == user_id, MoodSession.created_at < datetime.now(timezone.utc) - timedelta(days=30)))
    record = MoodSession(user_id=user_id, raw_text=body.text.strip() if body.consent else "", parsed=mood.model_dump(mode="json"), provider=provider, degraded=degraded, latency_ms=elapsed_ms)
    session.add(record)
    await session.flush()
    return record.id
