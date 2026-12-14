import asyncio
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
import numpy as np
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from waveform.auth.router import Login, Preferences
from waveform.auth.security import access_token
from waveform.core.config import Settings
from waveform.core.rate_limit import RateLimiter
from waveform.history.router import EventRequest, PlaybackEvent
from waveform.history.service import fingerprint
from waveform.library.playlists import PlaylistCreate, TrackIds
from waveform.mood.parser import GeminiMoodParser, LocalMoodParser, Mood, MoodService, palette
from waveform.mood.service import MoodInput, parse_input
from waveform.recommend.rerank import decay, mood_fit, score_track
from waveform.recommend.service import profile_signals


@pytest.mark.asyncio
@pytest.mark.parametrize("text,energy,activity",[("I'm stressed after work, play something calming",.2,"resting"),("energetic gym workout",.9,"exercise"),("rainy midnight drive",.4,"driving"),("happy upbeat party",.75,"celebrating"),("focus while coding",.45,"focusing")])
async def test_local_lexicon_understands_desired_music_without_model_or_key(text,energy,activity):
    parser=LocalMoodParser(lambda: (_ for _ in ()).throw(AssertionError("Not needed for exact lexicon")))
    mood=await parser.parse(text)
    assert mood.energy==energy and mood.activity==activity
    assert mood.tempo_range[0]<=mood.tempo_range[1]


@pytest.mark.asyncio
async def test_unfamiliar_text_uses_real_embedding_port_anchor_similarity():
    class Provider:
        def encode(self,texts):
            vectors=np.zeros((len(texts),384),dtype=np.float32)
            vectors[0,3]=1
            for i in range(7): vectors[i+1,i]=1
            return vectors
    mood=await LocalMoodParser(lambda:Provider()).parse("city skyline under a silver moon")
    assert mood.activity=="driving"


@pytest.mark.asyncio
async def test_provider_timeout_falls_back_and_opens_circuit():
    async def slow(text):
        await asyncio.sleep(1)
    remote=SimpleNamespace(parse=AsyncMock(side_effect=slow))
    local=LocalMoodParser(lambda:None)
    service=MoodService(local,remote,timeout=.01)
    start=time.perf_counter()
    mood,provider,degraded=await service.parse("calming")
    assert time.perf_counter()-start<.3
    assert mood.energy==.2 and provider=="local_rules_embeddings" and degraded
    await service.parse("calming")
    assert remote.parse.await_count==1


@pytest.mark.asyncio
async def test_optional_provider_invalid_output_falls_back_without_raw_error():
    service=MoodService(LocalMoodParser(lambda:None),SimpleNamespace(parse=AsyncMock(side_effect=ValueError("bad json"))))
    mood,provider,degraded=await service.parse("gym")
    assert mood.energy==.9 and degraded and provider=="local_rules_embeddings"


@pytest.mark.asyncio
async def test_gemini_schema_failure_retries_once_and_validates_response(monkeypatch):
    import waveform.mood.parser as module
    expected=Mood(valence=.7,energy=.2,tempo_range=(45,90),genres=[],activity="resting",confidence=.9)
    class Client:
        calls=0
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def post(self,*args,**kwargs):
            Client.calls+=1
            text="invalid JSON" if Client.calls==1 else expected.model_dump_json()
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{"candidates":[{"content":{"parts":[{"text":text}]}}]})
    monkeypatch.setattr(module.httpx,"AsyncClient",Client)
    actual=await GeminiMoodParser(Settings()).parse("calm")
    assert actual==expected and Client.calls==2


def test_rerank_exact_weights_mood_distance_and_skip_penalty():
    mood=Mood(valence=.5,energy=.5,tempo_range=(45,160),activity="listening",confidence=1)
    track=SimpleNamespace(id=uuid4(),valence=.5,energy=.5)
    weights={"semantic":.45,"mood":.25,"affinity":.2,"novelty":.1}
    score=score_track(track,.8,mood,{"affinity":1,"novelty":1,"skip_penalty":.12},weights)
    assert score["score"]==pytest.approx(.45*.8+.25+.2+.1-.12)
    assert mood_fit(.5,.5,mood)==1
    assert score_track(track,.8,mood,{"skip_penalty":.4},weights)["score"]<score["score"]


def test_cold_start_uses_popularity_and_mood_only():
    target=Mood(valence=.5,energy=.5,tempo_range=(45,160),activity="listening",confidence=1)
    track=SimpleNamespace(id=uuid4(),valence=.5,energy=.5)
    result=score_track(track,0,target,{"affinity":1,"skip_penalty":.4},{},cold_start=True,popularity=.5)
    assert result["score"]==pytest.approx(.85)
    assert result["strategy"]=="cold_start" and result["score_breakdown"]["affinity"]==0


def test_history_decay_has_fourteen_day_half_life():
    now=datetime.now(timezone.utc)
    assert decay(now-timedelta(days=14),now)==pytest.approx(.5)
    assert decay(now-timedelta(days=28),now)==pytest.approx(.25)
    assert decay(now+timedelta(days=1),now)==1


def test_completion_genre_affinity_decays_instead_of_becoming_permanent():
    now=datetime.now(timezone.utc); prior_id=uuid4()
    event=SimpleNamespace(track_id=prior_id,event_type="complete",completion_rate=1,occurred_at=now-timedelta(days=28))
    candidate=SimpleNamespace(id=uuid4(),tags=["ambient"])
    signal=profile_signals([event],set(),{prior_id:["ambient"]},now)(candidate)
    assert signal["affinity"]==pytest.approx(.1)


@pytest.mark.asyncio
async def test_redis_and_local_fallback_both_enforce_rate_limits():
    redis=SimpleNamespace(eval=AsyncMock(side_effect=[1,2,3]))
    limiter=RateLimiter(2)
    assert await limiter.check(redis,"user","mood")=="redis"
    await limiter.check(redis,"user","mood")
    with pytest.raises(HTTPException) as error: await limiter.check(redis,"user","mood")
    assert error.value.status_code==429
    outage=SimpleNamespace(eval=AsyncMock(side_effect=ConnectionError()))
    assert await limiter.check(outage,"other","mood")=="local_fallback"
    await limiter.check(outage,"other","mood")
    with pytest.raises(HTTPException): await limiter.check(outage,"other","mood")


def test_auth_tokens_are_audience_bound_and_separate_from_media_tokens():
    settings=Settings();user_id=uuid4();token=access_token(user_id,settings)
    assert jwt.decode(token,settings.jwt_signing_key.get_secret_value(),algorithms=["HS256"],audience="waveform-api",issuer="waveform-demo")["sub"]==str(user_id)
    with pytest.raises(jwt.PyJWTError): jwt.decode(token,settings.media_signing_key.get_secret_value(),algorithms=["HS256"])
    assert Login(email="  USER@example.com ").email=="user@example.com"


def test_playlist_validation_and_event_fingerprints_protect_retries():
    track_id=uuid4()
    with pytest.raises(ValidationError): PlaylistCreate(name="  ")
    with pytest.raises(ValidationError): TrackIds(track_ids=[track_id,track_id])
    body={"events":[{"track_id":str(track_id),"event_type":"play"}]}
    assert fingerprint(EventRequest.model_validate(body).model_dump(mode="json"))==fingerprint(EventRequest.model_validate(body).model_dump(mode="json"))
    with pytest.raises(ValidationError): PlaybackEvent(track_id=track_id,event_type="invalid")
    with pytest.raises(ValidationError): PlaybackEvent(track_id=track_id,event_type="play",completion_rate=2)
    with pytest.raises(ValidationError): MoodInput(text="x"*501)


@pytest.mark.asyncio
async def test_curated_playlist_read_allows_shared_while_mutations_require_ownership():
    from waveform.library.playlists import owned
    owner_id, other_id, curated_id = uuid4(), uuid4(), uuid4()
    curated = SimpleNamespace(id=curated_id, user_id=None, is_curated=True)

    class FakeSession:
        def __init__(self, result):
            self.result = result
        async def scalar(self, statement):
            return self.result

    assert await owned(FakeSession(curated), curated_id, other_id, allow_curated=True) is curated
    with pytest.raises(HTTPException) as err:
        await owned(FakeSession(None), curated_id, other_id, allow_curated=False)
    assert err.value.status_code == 404
    assert await owned(FakeSession(SimpleNamespace(id=curated_id, user_id=owner_id, is_curated=False)), curated_id, owner_id) is not None


@pytest.mark.asyncio
async def test_mood_inference_requires_consent_and_empty_input_uses_preferences():
    with pytest.raises(HTTPException) as error:
        await parse_input(MoodInput(text="calming"),None,None)
    assert error.value.status_code==403
    mood,provider,degraded=await parse_input(MoodInput(),None,SimpleNamespace(preferences={"mood_calibration":{"valence":.7,"energy":.8}}))
    assert mood.energy==.8 and provider=="preferences" and not degraded


def test_palette_categories_and_configuration_bounds():
    low=Mood(valence=.7,energy=.2,tempo_range=(45,90),activity="resting",confidence=1)
    high=low.model_copy(update={"energy":.9})
    dark=high.model_copy(update={"valence":.2})
    assert palette(low)!=palette(high)!=palette(dark)
    with pytest.raises(ValidationError): Settings(semantic_weight=.9)
    with pytest.raises(ValidationError): Preferences(audio_quality="400")
    with pytest.raises(ValidationError): Mood(valence=2,energy=.5,tempo_range=(90,45),activity="x",confidence=1)
