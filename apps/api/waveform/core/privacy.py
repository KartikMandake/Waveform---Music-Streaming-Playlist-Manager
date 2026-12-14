"""Scheduled retention and user-controlled deletion, independent of later activity."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.mood.models import MoodSession
from waveform.auth.models import User
from waveform.history.models import ListeningEvent


async def sweep_moods(resources):
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    async with AsyncSession(resources.database) as session, session.begin():
        await session.execute(update(User).where(
            User.current_aura_state["updated_at"].astext < cutoff.isoformat()
        ).values(current_aura_state={}, recommendation_version=User.recommendation_version + 1))
        result = await session.execute(delete(MoodSession).where(MoodSession.created_at < cutoff))
        await session.execute(update(ListeningEvent).where(
            ListeningEvent.occurred_at < cutoff, ListeningEvent.mood_context != {}
        ).values(mood_context={}))
    return result.rowcount


async def retention_loop(resources):
    while True:
        try:
            removed = await sweep_moods(resources)
            logging.getLogger("waveform.privacy").info("retention_sweep", extra={"deleted_count":removed})
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger("waveform.privacy").warning("retention_sweep_unavailable")
        await asyncio.sleep(resources.settings.retention_interval_seconds)
