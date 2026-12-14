"""Durable job state plus Redis broker; publishing a track happens only on success."""
from arq.connections import RedisSettings, create_pool
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.models import IngestionJob, Track
from waveform.catalog.recipes import RECIPES


async def enqueue_catalog(resources, repair=False):
    planned = []
    skipped = 0
    async with AsyncSession(resources.database) as session, session.begin():
        # Serialize seed planning, without holding a transaction while talking to Redis.
        await session.execute(text("SELECT pg_advisory_xact_lock(72866102)"))
        for recipe in RECIPES:
            track = await session.get(Track, recipe.id)
            job = await session.get(IngestionJob, recipe.job_id)
            if not repair and track and track.generation_version == recipe.version and job and job.status == "ready":
                skipped += 1
                continue
            if job is None:
                session.add(IngestionJob(id=recipe.job_id, track_id=recipe.id, status="queued", stage="queued", attempts=0))
            elif job.status != "processing":
                job.status, job.stage, job.error = "queued", "queued", None
            planned.append(recipe)
    pool = await create_pool(RedisSettings.from_dsn(resources.settings.redis_url.get_secret_value()))
    queued = 0
    try:
        for recipe in planned:
            job = await pool.enqueue_job("ingest_track", recipe.slug, _job_id=f"ingest:{recipe.job_id}", _queue_name="waveform:ingestion")
            queued += int(job is not None)
    finally:
        await pool.aclose()
    return {"queued": queued, "already_ready": skipped, "total": len(RECIPES)}


async def ingestion_status(resources):
    async with AsyncSession(resources.database) as session:
        jobs = (await session.scalars(select(IngestionJob).where(IngestionJob.id.in_([recipe.job_id for recipe in RECIPES])))).all()
    by_id = {job.id: job for job in jobs}
    entries = [{"track_id": str(recipe.id), "title": recipe.title, "status": by_id[recipe.job_id].status if recipe.job_id in by_id else "not_queued", "stage": by_id[recipe.job_id].stage if recipe.job_id in by_id else "not_queued", "attempts": by_id[recipe.job_id].attempts if recipe.job_id in by_id else 0, "error": by_id[recipe.job_id].error if recipe.job_id in by_id else None} for recipe in RECIPES]
    ready = sum(job["status"] == "ready" for job in entries)
    failed = sum(job["status"] == "failed" for job in entries)
    return {"status": "ready" if ready == len(RECIPES) else "failed" if failed else "preparing", "ready_count": ready, "total": len(RECIPES), "jobs": entries}
