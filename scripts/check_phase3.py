"""Exercise real authenticated APIs, ownership, recommendation and outage behavior."""
import argparse
import json
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import httpx


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:4173/api")
    parser.add_argument("--resilience",action="store_true")
    args=parser.parse_args()
    checks=[]
    client=httpx.Client(base_url=args.url,timeout=40)
    def check(name,condition=True):
        if not condition: raise AssertionError(name)
        checks.append({"check":name,"status":"passed"})
        print("PASS "+name,flush=True)
    def call(method,path,token=None,body=None,status=200,headers=None):
        response=client.request(method,path,json=body,headers={**({"Authorization":"Bearer "+token} if token else {}),**(headers or {})})
        if response.status_code!=status:
            raise AssertionError(f"{method} {path}: expected {status}, got {response.status_code}: {response.text[:300]}")
        return response.json() if response.content and "application/json" in response.headers.get("content-type","") else None
    def login(email): return call("POST","/auth/login",body={"email":email})
    suffix=uuid4().hex
    owner=login(f"api-check-{suffix}@waveform.local")
    other=login(f"other-check-{suffix}@waveform.local")
    a,b=owner["access_token"],other["access_token"]
    ids=[item["id"] for item in call("GET","/catalog/tracks")["tracks"]]
    check("email-only local login issues distinct identities",owner["user"]["id"]!=other["user"]["id"])
    call("GET","/library",status=401)
    call("GET","/me",token="invalid",status=401)
    check("private APIs reject missing or invalid sessions")

    playlist=call("POST","/playlists",a,{"name":"Integration collection","description":"Disposable test collection"},status=201)
    pid=playlist["id"]
    playlist=call("POST",f"/playlists/{pid}/tracks",a,{"track_ids":ids[:3]})
    check("playlist creation and ordered track addition",[track["id"] for track in playlist["tracks"]]==ids[:3])
    duplicate=call("POST",f"/playlists/{pid}/tracks",a,{"track_ids":[ids[0]]})
    check("adding an existing playlist track does not duplicate it",duplicate["track_count"]==3)
    for method,path,body in (("GET",f"/playlists/{pid}",None),("PATCH",f"/playlists/{pid}",{"name":"not yours"}),("POST",f"/playlists/{pid}/tracks",{"track_ids":[ids[4]]}),("PUT",f"/playlists/{pid}/tracks",{"track_ids":ids[:3]}),("DELETE",f"/playlists/{pid}/tracks/{ids[0]}",None),("DELETE",f"/playlists/{pid}",None),("GET",f"/playlists/{pid}/queue",None)):
        call(method,path,b,body,status=404)
    check("all playlist operations enforce ownership without leaking existence")
    reverse=list(reversed(ids[:3]))
    playlist=call("PUT",f"/playlists/{pid}/tracks",a,{"track_ids":reverse})
    check("playlist reorder is atomic and preserves membership",[track["id"] for track in playlist["tracks"]]==reverse)
    call("PUT",f"/playlists/{pid}/tracks",a,{"track_ids":ids[:2]},status=422)
    call("PUT",f"/playlists/{pid}/tracks",a,{"track_ids":[ids[0],ids[0],ids[1]]},status=422)
    call("POST",f"/playlists/{pid}/tracks",a,{"track_ids":[str(uuid4())]},status=404)
    check("invalid playlist edits leave its order intact",[track["id"] for track in call("GET",f"/playlists/{pid}",a)["tracks"]]==reverse)
    call("PATCH",f"/playlists/{pid}",a,{"name":"Renamed collection"})
    queue=call("GET",f"/playlists/{pid}/queue",a)
    shuffled=call("GET",f"/playlists/{pid}/queue?shuffle=true",a)
    check("renamed playlist exposes ordered and shuffled queues",queue["name"]=="Renamed collection" and [track["id"] for track in queue["queue"]]==reverse and {track["id"] for track in shuffled["queue"]}==set(reverse))
    playlist=call("DELETE",f"/playlists/{pid}/tracks/{ids[1]}",a)
    check("track removal compacts playlist positions",[track["position"] for track in playlist["tracks"]]==[0,1])
    call("DELETE",f"/playlists/{pid}",a,status=204)
    call("GET",f"/playlists/{pid}",a,status=404)
    call("GET",f"/tracks/{ids[0]}/stream")
    check("playlist deletion does not delete catalog media")

    check("saved library toggles idempotently",call("PUT",f"/library/{ids[0]}",a,{"saved":True})["changed"] and not call("PUT",f"/library/{ids[0]}",a,{"saved":True})["changed"])
    check("saved libraries are isolated",call("GET","/library",a)["total"]==1 and call("GET","/library",b)["total"]==0)
    call("PUT",f"/library/{ids[0]}",a,{"saved":False})
    check("saved tracks can be removed",not call("GET",f"/library/{ids[0]}",a)["saved"])
    call("PUT",f"/library/{ids[0]}",a,{"saved":True})

    batch={"events":[{"id":str(uuid4()),"track_id":ids[2],"event_type":"play"},{"id":str(uuid4()),"track_id":ids[2],"event_type":"skip","position_ms":4000}]}
    key=uuid4().hex
    first=call("POST","/events",a,batch,headers={"Idempotency-Key":key})
    replay=call("POST","/events",a,batch,headers={"Idempotency-Key":key})
    check("playback event batches are idempotent",first["accepted"]==2 and replay["replayed"])
    call("POST","/events",a,{"events":[{"track_id":ids[1],"event_type":"play"}]},headers={"Idempotency-Key":key},status=409)
    duplicate=call("POST","/events",a,batch,headers={"Idempotency-Key":uuid4().hex})
    check("event IDs deduplicate across batches and changed payloads conflict",duplicate["accepted"]==0 and duplicate["duplicates"]==2)
    history=call("GET","/history",a)["events"]
    check("append-only playback history remains scoped to its owner",sum(event["event_type"] in ("play","skip") for event in history)==2 and not call("GET","/history",b)["events"])
    home=call("GET","/home",a)
    check("home aggregates saves, recents, resume positions and recommendations",home["your_tracks_count"]==1 and home["recently_played"][0]["resume_position_ms"]==4000 and home["recommendations"])
    found=call("GET","/tracks/search?q=Still%20Water",a)
    semantic=call("GET","/tracks/search?q=rainy%20midnight%20drive",a)
    check("title and natural-language search use the catalog",found["tracks"][0]["title"]=="Still Water" and len(semantic["tracks"])==12)

    call("POST","/mood/parse",a,{"text":"calming"},status=403)
    call("POST","/mood/parse",a,{"text":"x"*501,"consent":True},status=422)
    parsed=call("POST","/mood/parse",a,{"text":"I'm stressed after work, play something calming","consent":True})
    check("mood parsing validates consent and input and chooses desired calm",parsed["mood"]["energy"]<.4 and not parsed["degraded"])
    mood={"text":"calming peaceful music","consent":True}
    play=call("POST","/aura/play",a,mood)
    check("Play Waveform returns a real filtered personalized queue",play["queue"] and all(45<=track["bpm"]<=90 and track["id"]!=ids[2] for track in play["queue"]))
    for track in play["queue"]:
        breakdown=track["score_breakdown"]
        assert abs(track["score"]-(sum(value for key,value in breakdown.items() if key!="skip_penalty")-breakdown["skip_penalty"]))<1e-9
    check("recommendations expose exact score contributions and measured trace stages",len(play["palette"])==3 and all(stage in play["trace"] for stage in ("request_id","embedding_ms","vector_search_ms","rerank_ms","queue_ms")))
    cached=call("POST","/aura/play",a,mood)
    check("same user and mood reuse the recommendation cache",cached["trace"]["cache"]=="hit")
    call("PUT",f"/library/{ids[1]}",a,{"saved":True})
    invalidated=call("POST","/aura/play",a,mood)
    check("library edits invalidate personalized recommendation cache",invalidated["trace"]["cache"]=="miss")
    cold=call("POST","/aura/play",b,{})
    check("new identities use the mood/popularity cold-start policy",cold["queue"] and all(track["strategy"]=="cold_start" for track in cold["queue"]))
    prefs={"audio_quality":"192","ai_sensitivity":1,"mood_calibration":{"valence":.8,"energy":.8}}
    call("PUT","/me/preferences",a,prefs)
    check("audio and AI preferences persist",call("GET","/me",a)["preferences"]==prefs)
    profiles=[]
    for email in ("calm@waveform.local","energy@waveform.local"):
        token=login(email)["access_token"]
        response=call("GET","/home",token)
        profiles.append([track["id"] for track in response["recommendations"]])
        assert response["your_tracks_count"]==3 and response["recently_played"]
    check("two seeded profiles produce different personalized recommendations",profiles[0]!=profiles[1])

    rate_token=login(f"rate-check-{suffix}@waveform.local")["access_token"]
    for _ in range(30): call("POST","/mood/parse",rate_token,{"text":"calming","consent":True})
    call("POST","/mood/parse",rate_token,{"text":"calming","consent":True},status=429)
    check("AI endpoint rate limits are enforced")

    if args.resilience:
        outage_batch={"events":[{"id":str(uuid4()),"track_id":ids[5],"event_type":"play"}]}
        outage_key=uuid4().hex
        try:
            subprocess.run(["docker","compose","stop","redis"],check=True,timeout=30)
            degraded=call("POST","/aura/play",a,mood)
            check("Redis outage falls back to database ranking and local rate limits",degraded["queue"] and degraded["trace"]["degraded"] and degraded["trace"]["rate_limit"]=="local_fallback")
            check("history commits while Redis is down",call("POST","/events",a,outage_batch,headers={"Idempotency-Key":outage_key})["accepted"]==1)
            durable=call("GET","/home",a)
            check("home resumes the durable queue during Redis outage",[track["id"] for track in durable["current_queue"]]==[track["id"] for track in degraded["queue"]] and durable["current_mood"]==degraded["mood"])
        finally:
            subprocess.run(["docker","compose","start","redis"],check=True,timeout=30)
        for _ in range(40):
            if client.get("/readyz").status_code==200: break
            time.sleep(1)
        check("Redis and worker recover",client.get("/readyz").status_code==200)
        check("events accepted during outage are still idempotent",call("POST","/events",a,outage_batch,headers={"Idempotency-Key":outage_key})["replayed"])
        restored=call("GET","/home",a)
        check("stale Redis queue cannot overwrite newer database state",[track["id"] for track in restored["current_queue"]]==[track["id"] for track in degraded["queue"]] and restored["current_mood"]==degraded["mood"])

    Path("docs/artifacts/phase-3-runtime-checks.json").write_text(json.dumps({"checks":checks,"queue_example":[{"title":track["title"],"score":track["score"],"why":track["why"]} for track in play["queue"]],"trace_example":play["trace"],"profiles_differ":profiles[0]!=profiles[1]},indent=2)+"\n",encoding="utf-8")
    client.close()


if __name__=="__main__": main()
