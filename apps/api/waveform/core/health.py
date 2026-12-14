import asyncio

from sqlalchemy import text

from waveform.core.resources import Resources


async def check_dependencies(resources: Resources) -> dict[str, dict[str, str]]:
    async def postgres():
        async with resources.database.connect() as connection:
            version = await connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
            if not version:
                raise RuntimeError("pgvector extension missing")
            return f"Postgres connected; pgvector {version}"

    async def redis():
        await resources.redis.ping()
        return "Redis responding"

    async def storage():
        await asyncio.to_thread(resources.storage.head_bucket, Bucket=resources.settings.s3_bucket)
        return "Private media bucket reachable"

    async def worker():
        heartbeat = await resources.redis.get("waveform:worker:health")
        if not heartbeat:
            raise RuntimeError("worker heartbeat missing")
        return "Arq worker heartbeat present"

    async def probe(name, callback):
        try:
            # Neon can need a cold compute resume before accepting a connection.
            timeout = 12 if name == 'postgres' and resources.settings.environment != 'local' else 4
            detail = await asyncio.wait_for(callback(), timeout=timeout)
            return name, {"status": "ok", "detail": detail}
        except Exception:
            if (name=="worker" and not resources.settings.worker_required) or (name=="redis" and not resources.settings.redis_required):
                return name, {"status":"optional","detail":f"{name} unavailable; configured serving fallback enabled"}
            # Do not expose connection URLs, SDK errors, or credentials in health output.
            return name, {"status": "unavailable", "detail": f"{name} is not ready"}

    return dict(await asyncio.gather(*(probe(name, callback) for name, callback in (
        ("postgres", postgres), ("redis", redis), ("minio", storage), ("worker", worker),
    ))))
