import asyncio
from fastapi import APIRouter, Request, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.ingestion import ingestion_status
from waveform.catalog.media import issue_token, media_url, track_prefix
from waveform.catalog.models import Track
from waveform.auth.models import User
from waveform.auth.security import current_user
from waveform.catalog.serialize import track_response
from waveform.recommend.embedding import VERSION, get_embedding_provider

# Route handlers stay in this module; shared infrastructure lives in core.
router = APIRouter(tags=["catalog"])


@router.get("/catalog/status")
async def status(request: Request):
    return await ingestion_status(request.app.state.resources)


@router.get("/catalog/tracks")
async def tracks(request: Request):
    resources = request.app.state.resources
    async with AsyncSession(resources.database) as session:
        records = (await session.scalars(select(Track).order_by(Track.bpm, Track.title))).all()
    result = [track_response(track, resources.settings) for track in records]
    return {"tracks": result, "total": len(result)}


@router.get("/tracks/search")
async def search(request: Request, q: str = Query(default="",max_length=500), limit: int = Query(default=24,ge=1,le=100), user: User = Depends(current_user)):
    resources = request.app.state.resources
    query = q.strip()
    async with AsyncSession(resources.database) as session:
        if query:
            vector = await asyncio.to_thread(lambda:get_embedding_provider(resources.settings.model_directory).encode([query])[0].tolist())
            distance = Track.embedding.cosine_distance(vector)
            matches = (await session.execute(select(Track,distance).where(Track.embedding_version==VERSION).order_by(distance).limit(200))).all()
            matches.sort(key=lambda item:(query.lower() not in item[0].title.lower(),float(item[1]),item[0].title))
            return {"tracks":[track_response(track,resources.settings,semantic_similarity=max(0,1-float(distance))) for track,distance in matches[:limit]],"query":query}
        records = (await session.scalars(select(Track).order_by(Track.bpm).limit(limit))).all()
    return {"tracks":[track_response(track,resources.settings) for track in records],"query":query}
