"""Opt-in integration against the running Compose database/vector/cache stack."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest


@pytest.mark.skipif(not os.getenv("WAVEFORM_INTEGRATION_URL"),reason="Set WAVEFORM_INTEGRATION_URL to run against real Compose services")
def test_aura_play_and_concurrent_event_ingestion_against_real_services():
    with httpx.Client(base_url=os.environ["WAVEFORM_INTEGRATION_URL"],timeout=40) as client:
        identity=client.post("/auth/login",json={"email":f"pytest-{uuid4().hex}@waveform.local"})
        assert identity.status_code==200
        headers={"Authorization":"Bearer "+identity.json()["access_token"]}
        request={"text":"calming peaceful music","consent":True}
        response=client.post("/aura/play",json=request,headers=headers)
        assert response.status_code==200
        result=response.json()
        assert result["queue"] and result["trace"]["cache"]=="miss"
        assert result["trace"]["embedding_ms"]>0 and result["trace"]["vector_search_ms"]>0
        assert all(45<=track["bpm"]<=90 for track in result["queue"])
        assert len(result["palette"])==3
        track_id=result["queue"][0]["id"]
        payload={"events":[{"id":str(uuid4()),"track_id":track_id,"event_type":"play"},{"id":str(uuid4()),"track_id":track_id,"event_type":"skip","position_ms":4000}]}
        batch_headers={**headers,"Idempotency-Key":uuid4().hex}
        def ingest(_):
            return client.post("/events",json=payload,headers=batch_headers)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(ingest,range(2)))
        assert all(reply.status_code==200 for reply in replies)
        assert sorted(reply.json()["replayed"] for reply in replies)==[False,True]
        history=client.get("/history",headers=headers).json()["events"]
        assert len(history)==2
        repeated=client.post("/aura/play",json=request,headers=headers).json()
        assert repeated["trace"]["cache"]=="miss"
        assert all(track["id"]!=track_id for track in repeated["queue"])
