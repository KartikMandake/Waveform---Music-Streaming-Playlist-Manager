import asyncio
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.models import Track
from waveform.catalog.serialize import track_response
from waveform.history.models import ListeningEvent
from waveform.history.service import fingerprint
from waveform.library.models import UserTrack
from waveform.recommend.embedding import VERSION, get_embedding_provider
from waveform.recommend.rerank import decay, score_track


def profile_signals(events, saved, tags, now, half_life=14):
    completions, skips, plays = defaultdict(float), defaultdict(float), defaultdict(float)
    positive_genres = defaultdict(float)
    saved_genres = {tag for track_id in saved for tag in tags.get(track_id, [])[:1]}
    for event in events:
        weight = decay(event.occurred_at, now, half_life)
        if event.event_type == "complete":
            completions[event.track_id] = max(completions[event.track_id], event.completion_rate * weight)
            if event.completion_rate >= .8:
                for genre in tags.get(event.track_id, [])[:1]:
                    positive_genres[genre] = max(positive_genres[genre],event.completion_rate*weight)
        elif event.event_type == "skip":
            skips[event.track_id] += .12 * weight
        elif event.event_type == "play":
            plays[event.track_id] += weight
    def signals(track):
        genre_strength = max((1.0 if genre in saved_genres else positive_genres[genre] for genre in track.tags[:1]),default=0)
        affinity = 1.0 if track.id in saved else min(1.0, .7 * completions[track.id] + .4*genre_strength)
        return {"affinity": affinity, "skip_penalty": min(.4, skips[track.id]), "novelty": max(0, 1 - plays[track.id] / 3)}
    return signals


async def load_ranked(resources, ranks):
    if not ranks:
        return []
    async with AsyncSession(resources.database) as session:
        tracks = (await session.scalars(select(Track).where(Track.id.in_([UUID(rank["track_id"]) for rank in ranks])))).all()
    by_id = {str(track.id): track for track in tracks}
    return [track_response(by_id[rank["track_id"]], resources.settings, **{key:value for key,value in rank.items() if key != "track_id"}) for rank in ranks if rank["track_id"] in by_id]


async def recommend(resources, user, mood, query, limit=6):
    clock = time.perf_counter
    settings = resources.settings
    timings = {"embedding_ms":0.0,"vector_search_ms":0.0,"rerank_ms":0.0,"cache":"miss","candidate_count":0,"degraded":False}
    async with AsyncSession(resources.database) as session:
        count, updated = (await session.execute(select(func.count(Track.id), func.max(Track.updated_at)))).one()
    key = "recommend:" + fingerprint({"user":str(user.id),"revision":user.recommendation_version,"catalog":[count,str(updated),VERSION],"mood":mood.model_dump(mode="json"),"bucket":[round(mood.valence,1),round(mood.energy,1)],"query":query.strip().lower(),"limit":limit,"recent_count":settings.recent_exclusion_count,"weights":[settings.semantic_weight,settings.mood_weight,settings.affinity_weight,settings.novelty_weight],"half_life":settings.history_half_life_days})
    start = clock()
    try:
        cached = await resources.redis.get(key)
        if cached:
            result = json.loads(cached)
            timings.update(cache="hit",candidate_count=result["candidate_count"],strategy=result["ranks"][0]["strategy"] if result["ranks"] else "empty",cache_lookup_ms=round((clock()-start)*1000,2))
            return result["ranks"], timings
    except Exception:
        timings.update(cache="unavailable",degraded=True)
    timings["cache_lookup_ms"] = round((clock()-start)*1000,2)
    start = clock()
    vector = await asyncio.to_thread(lambda: get_embedding_provider(settings.model_directory).encode([query])[0].tolist())
    timings["embedding_ms"] = round((clock()-start)*1000,2)
    start = clock()
    async with AsyncSession(resources.database) as session:
        recent = list((await session.scalars(select(ListeningEvent.track_id).where(ListeningEvent.user_id == user.id, ListeningEvent.event_type == "play").order_by(ListeningEvent.occurred_at.desc()).limit(settings.recent_exclusion_count))).all()) if settings.recent_exclusion_count else []
        distance = Track.embedding.cosine_distance(vector)
        statement = select(Track, distance.label("distance")).where(Track.bpm.between(*mood.tempo_range), Track.embedding_version == VERSION)
        if recent:
            statement = statement.where(Track.id.not_in(recent))
        # Filtered ANN may need to scan past excluded records to fill candidates.
        await session.execute(text("SET LOCAL hnsw.ef_search = 200"))
        await session.execute(text("SET LOCAL hnsw.iterative_scan = 'strict_order'"))
        candidates = (await session.execute(statement.order_by(distance).limit(200))).all()
        timings["vector_search_ms"] = round((clock()-start)*1000,2)
        events = list((await session.scalars(select(ListeningEvent).where(ListeningEvent.user_id == user.id).order_by(ListeningEvent.occurred_at.desc()).limit(500))).all())
        saved = set((await session.scalars(select(UserTrack.track_id).where(UserTrack.user_id == user.id))).all())
        ids = saved | {event.track_id for event in events}
        tags = dict((await session.execute(select(Track.id, Track.tags).where(Track.id.in_(ids)))).all()) if ids else {}
        popular = dict((await session.execute(select(ListeningEvent.track_id, func.count()).where(ListeningEvent.event_type == "complete").group_by(ListeningEvent.track_id))).all())
    start = clock()
    signals = profile_signals(events, saved, tags, datetime.now(timezone.utc), settings.history_half_life_days)
    weights = {name:getattr(settings, name + "_weight") for name in ("semantic","mood","affinity","novelty")}
    cold = not saved and not any(event.event_type in ("play","complete","skip") for event in events)
    maximum = max(popular.values(), default=1)
    ranks = [score_track(track, 1-float(distance), mood, signals(track), weights, cold_start=cold, popularity=popular.get(track.id,0)/maximum) for track,distance in candidates]
    ranks.sort(key=lambda rank:(-rank["score"],rank["track_id"]))
    ranks = ranks[:limit]
    timings.update(rerank_ms=round((clock()-start)*1000,2),candidate_count=len(candidates),strategy="cold_start" if cold else "personalized")
    try:
        await resources.redis.set(key,json.dumps({"ranks":ranks,"candidate_count":len(candidates)}),ex=settings.recommendation_cache_seconds)
    except Exception:
        timings.update(cache="unavailable",degraded=True)
    return ranks,timings
