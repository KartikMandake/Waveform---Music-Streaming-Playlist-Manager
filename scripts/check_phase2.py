"""Real catalog, HLS, vector, privacy, idempotency and repair checks."""
import argparse
import json
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.request import Request, urlopen


def inside(script, service="api"):
    result = subprocess.run(["docker", "compose", "exec", "-T", service, "python", "-"], input=script, text=True, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(f"Container validation failed: {result.stderr[-1000:]}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:4173")
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    checks = []
    def check(name, value):
        if not value:
            raise AssertionError(name)
        checks.append({"check": name, "status": "passed"})
        print(f"PASS {name}", flush=True)
    def fetch(url, headers=None):
        try:
            with urlopen(Request(urljoin(args.url, url), headers=headers or {}), timeout=15) as response:
                return response.status, response.read(), dict(response.headers)
        except HTTPError as error:
            return error.code, error.read(), dict(error.headers)
    def ready():
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            code, body, _ = fetch("/api/catalog/status")
            if code != 200:
                time.sleep(2)
                continue
            state = json.loads(body)
            if state["status"] == "ready":
                return state
            if any(job["status"] == "failed" and job["attempts"] >= 3 for job in state["jobs"]):
                raise RuntimeError("An ingestion job exhausted its retries")
            time.sleep(2)
        raise TimeoutError("Catalog did not become ready")

    status = ready()
    check("twelve durable ingestion jobs ready", status["ready_count"] == status["total"] == 12)
    tracks = json.loads(fetch("/api/catalog/tracks")[1])["tracks"]
    check("twelve unique playable catalog records", len(tracks) == len({track["id"] for track in tracks}) == 12)
    object_count = 0
    for track in tracks:
        stream = json.loads(fetch(f"/api/tracks/{track['id']}/stream")[1])
        code, master, _ = fetch(stream["url"])
        variants = [line for line in master.decode().splitlines() if line and not line.startswith("#")]
        assert code == 200 and len(variants) == 2
        assert "/v96/" in variants[0] and "/v192/" in variants[1]
        for variant in variants:
            assert parse_qs(urlparse(variant).query).get("token")
            code, playlist, _ = fetch(variant)
            assert code == 200 and b"#EXT-X-ENDLIST" in playlist
            segments = [line for line in playlist.decode().splitlines() if line and not line.startswith("#")]
            assert len(segments) >= 6 and all(parse_qs(urlparse(segment).query).get("token") for segment in segments)
            code, body, _ = fetch(segments[0])
            assert code == 200 and body[0] == 0x47
            object_count += len(segments)
        assert fetch(track["artwork_url"])[0] == 200
    check("all tracks expose valid 96k/192k VOD HLS, segments, and artwork", object_count >= 144)

    first = tracks[0]
    stream = json.loads(fetch(f"/api/tracks/{first['id']}/stream")[1])["url"]
    master = fetch(stream)[1].decode()
    variant = next(line for line in master.splitlines() if line and not line.startswith("#"))
    segment = next(line for line in fetch(variant)[1].decode().splitlines() if line and not line.startswith("#"))
    code, chunk, headers = fetch(segment, {"Range": "bytes=0-99"})
    check("segment byte ranges support seeking", code == 206 and len(chunk) == 100 and any(name.lower() == "content-range" for name in headers))
    check("unsigned and tampered media URLs are denied", fetch(segment.split("?")[0])[0] == 403 and fetch(segment.split("?")[0] + "?token=invalid")[0] == 403)
    foreign = segment.replace(first["id"], tracks[1]["id"])
    check("media token cannot access another track", fetch(foreign)[0] == 403)

    database_script = """
import asyncio, json
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.core.config import get_settings
from waveform.core.resources import Resources
from waveform.catalog.models import Track
async def run():
    resources = Resources(get_settings())
    try:
        async with AsyncSession(resources.database) as session:
            tracks = (await session.scalars(select(Track).order_by(Track.bpm))).all()
        print(json.dumps([{'id':str(t.id),'title':t.title,'created_at':t.created_at.isoformat(),'dimension':len(t.embedding),'norm':float(np.linalg.norm(t.embedding)),'embedding_model':t.embedding_model,'embedding_version':t.embedding_version,'duration_ms':t.duration_ms,'features':t.ingestion_metadata['features'],'objects':len(t.ingestion_metadata['objects'])} for t in tracks]))
    finally: await resources.close()
asyncio.run(run())
"""
    before = json.loads(inside(database_script))
    check("measured features and normalized 384-dimensional vectors persisted", all(track["dimension"] == 384 and abs(track["norm"] - 1) < .001 and track["features"]["rms"] > .01 and track["duration_ms"] == 24000 for track in before))
    model = json.loads(inside("""
import json, socket
import numpy as np
from unittest.mock import patch
from waveform.core.config import get_settings
from waveform.recommend.embedding import get_embedding_provider
def blocked(*args,**kwargs): raise AssertionError('Runtime network is forbidden')
with patch.object(socket.socket,'connect',blocked):
    provider=get_embedding_provider(get_settings().model_directory)
    vectors=provider.encode(['peaceful calming ambient music','peaceful calming ambient music','energetic gym workout music'])
print(json.dumps({'shape':list(vectors.shape),'identical_similarity':float(vectors[0]@vectors[1]),'different_similarity':float(vectors[0]@vectors[2]),'nonconstant':bool(np.std(vectors)>0.001)}))
"""))
    check("real pinned MiniLM inference works with runtime network blocked", model["shape"] == [3,384] and model["identical_similarity"] > .999 and model["different_similarity"] < .99 and model["nonconstant"])
    private = json.loads(inside("""
import asyncio, json, time, jwt
from urllib.request import urlopen
from urllib.error import HTTPError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.catalog.models import Track
from waveform.catalog.media import track_prefix
from waveform.core.config import get_settings
from waveform.core.resources import Resources
async def run():
    settings=get_settings(); resources=Resources(settings)
    try:
        async with AsyncSession(resources.database) as session: track=await session.scalar(select(Track).order_by(Track.bpm))
        prefix=track_prefix(track,settings)
        denied=False; expired=False
        try: urlopen(f'{settings.s3_endpoint_url}/{settings.s3_bucket}/{prefix}master.m3u8',timeout=5)
        except HTTPError as error: denied=error.code==403
        token=jwt.encode({'sub':str(track.id),'prefix':prefix,'exp':int(time.time())-1},settings.media_signing_key.get_secret_value(),algorithm='HS256')
        try: urlopen(f'http://localhost:8000/media/{track.id}/master.m3u8?token={token}',timeout=5)
        except HTTPError as error: expired=error.code==403
        print(json.dumps({'anonymous_denied':denied,'expired_denied':expired}))
    finally: await resources.close()
asyncio.run(run())
"""))
    check("private bucket and expired stream URLs are denied", private["anonymous_denied"] and private["expired_denied"])
    decode = subprocess.run(["docker","compose","exec","-T","worker","ffmpeg","-hide_banner","-loglevel","error","-i",f"http://nginx{stream}","-f","null","-"], capture_output=True, timeout=60)
    check("FFmpeg decodes a complete signed HLS stream through the gateway", decode.returncode == 0)
    seed = subprocess.run(["docker","compose","exec","-T","api","python","-m","waveform.seed","--wait"], capture_output=True, text=True, timeout=60)
    check("repeat seed skips all ready tracks", seed.returncode == 0 and '"already_ready": 12' in seed.stdout and '"queued": 0' in seed.stdout)
    after = json.loads(inside(database_script))
    check("repeat seed preserves IDs, creation times, and vector metadata", before == after)

    if args.repair:
        inside("""
import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from waveform.catalog.models import Track
from waveform.core.config import get_settings
from waveform.core.resources import Resources
async def run():
    resources=Resources(get_settings())
    try:
        async with AsyncSession(resources.database) as session: track=await session.scalar(select(Track).order_by(Track.bpm))
        key=next(item['key'] for item in track.ingestion_metadata['objects'] if item['key'].endswith('.ts'))
        resources.storage.delete_object(Bucket=resources.settings.s3_bucket,Key=key)
    finally: await resources.close()
asyncio.run(run())
""")
        repair = subprocess.run(["docker","compose","exec","-T","api","python","-m","waveform.seed","--repair","--wait"], capture_output=True, text=True, timeout=300)
        check("missing generated object repaired through the worker", repair.returncode == 0)
        ready()
        check("repair preserves catalog identity and measured metadata", json.loads(inside(database_script)) == before)

    Path("docs/artifacts/phase-2-runtime-checks.json").write_text(json.dumps({"checks":checks,"tracks":before,"model_check":model,"hls_segment_references":object_count},indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
