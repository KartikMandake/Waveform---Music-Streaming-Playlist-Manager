"""Verify the running Compose stack without paid keys or host-side packages."""
import argparse
import json
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:4173")
    parser.add_argument("--resilience", action="store_true", help="Temporarily stop this project's Redis, verify liveness/readiness, then restore it")
    args = parser.parse_args()
    results = []

    def fetch(path):
        try:
            with urlopen(Request(args.url + path, headers={"X-Request-ID": "phase1-check"}), timeout=10) as response:
                return response.status, response.read().decode(), dict(response.headers)
        except HTTPError as error:
            return error.code, error.read().decode(), dict(error.headers)

    def check(name, condition):
        if not condition:
            raise RuntimeError(f"Failed: {name}")
        results.append({"check": name, "status": "passed"})
        print(f"PASS {name}")

    check("web app served", "Waveform" in fetch("/")[1])
    status, body, headers = fetch("/api/healthz")
    check("API live through nginx", status == 200 and json.loads(body)["service"] == "waveform-api")
    check("request ID returned", bool(next((value for name, value in headers.items() if name.lower() == "x-request-id"), "")))
    status, body, _ = fetch("/api/readyz")
    ready = json.loads(body)
    check("Postgres, pgvector, Redis, MinIO and worker ready", status == 200 and ready["status"] == "ready" and len(ready["checks"]) == 4)
    schema = json.loads(fetch("/api/openapi.json")[1])
    check("OpenAPI behind gateway", schema["info"]["title"] == "Waveform API" and "/readyz" in schema["paths"])
    check("Swagger UI served", fetch("/api/docs")[0] == 200)

    probe = """
import asyncio
from arq.connections import create_pool, RedisSettings
from waveform.core.config import get_settings
async def run():
    pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url.get_secret_value()))
    try:
        job = await pool.enqueue_job('probe_job', _queue_name='waveform:ingestion')
        result = await job.result(timeout=15)
        assert result == {'status':'ok', 'worker':'waveform'}
    finally:
        await pool.aclose()
asyncio.run(run())
"""
    subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-c", probe], check=True, timeout=30)
    check("Arq broker-to-worker round trip", True)

    storage_probe = """
from urllib.request import urlopen
from urllib.error import HTTPError
from waveform.core.config import get_settings
from waveform.core.storage import create_storage_client
settings = get_settings()
storage = create_storage_client(settings)
key = 'phase1/verification.txt'
try:
    storage.put_object(Bucket=settings.s3_bucket, Key=key, Body=b'waveform-phase1')
    url = storage.generate_presigned_url('get_object', Params={'Bucket':settings.s3_bucket,'Key':key}, ExpiresIn=60)
    assert urlopen(url, timeout=5).read() == b'waveform-phase1'
    try:
        urlopen(f'{settings.s3_endpoint_url}/{settings.s3_bucket}/{key}', timeout=5)
        raise AssertionError('Anonymous access unexpectedly succeeded')
    except HTTPError as error:
        assert error.code == 403
finally:
    storage.delete_object(Bucket=settings.s3_bucket, Key=key)
    storage.close()
"""
    subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-c", storage_probe], check=True, timeout=30)
    check("private S3 objects, signed reads, and cleanup", True)

    if args.resilience:
        try:
            subprocess.run(["docker", "compose", "stop", "redis"], check=True, timeout=30)
            check("API liveness during Redis outage", fetch("/api/healthz")[0] == 200)
            status, body, _ = fetch("/api/readyz")
            check("readiness detects Redis outage", status == 503 and json.loads(body)["checks"]["redis"]["status"] == "unavailable")
        finally:
            subprocess.run(["docker", "compose", "start", "redis"], check=True, timeout=30)
        for _ in range(30):
            if fetch("/api/readyz")[0] == 200:
                break
            time.sleep(1)
        check("readiness recovers after Redis restart", fetch("/api/readyz")[0] == 200)

    output = Path("docs/artifacts/phase-1-runtime-checks.json")
    output.write_text(json.dumps({"base_url": args.url, "readiness": ready, "checks": results}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
