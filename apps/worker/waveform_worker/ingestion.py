import asyncio
import hashlib
import logging
import mimetypes
from pathlib import Path
from tempfile import TemporaryDirectory

from arq import Retry
from sqlalchemy import text, update, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from waveform.catalog.models import IngestionJob, Track
from waveform.catalog.recipes import BY_SLUG
from waveform.recommend.embedding import MODEL, VERSION, get_embedding_provider
from waveform_worker.audio import artwork, encode_hls, extract_features, synthesize


async def job_stage(resources, recipe, status, stage, error=None, increment=False):
    values = {"status": status, "stage": stage, "error": error}
    if increment:
        values["attempts"] = IngestionJob.attempts + 1
    async with AsyncSession(resources.database) as session, session.begin():
        await session.execute(update(IngestionJob).where(IngestionJob.id == recipe.job_id).values(**values))


def objects_present(storage, bucket, objects):
    for item in objects:
        try:
            result = storage.head_object(Bucket=bucket, Key=item["key"])
            if result["ContentLength"] != item["size"] or result.get("Metadata", {}).get("sha256") != item["sha256"]:
                return False
        except Exception:
            return False
    return bool(objects)


def upload(storage, bucket, prefix, directory):
    objects = []
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        key = prefix + path.relative_to(directory).as_posix()
        digest = hashlib.sha256(data).hexdigest()
        content_type = {".m3u8": "application/vnd.apple.mpegurl", ".ts": "video/mp2t", ".svg": "image/svg+xml"}.get(path.suffix, "application/octet-stream")
        storage.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type, Metadata={"sha256": digest, "source": "waveform-generated"})
        objects.append({"key": key, "size": len(data), "sha256": digest})
    return objects


async def _ingest_track(context, slug):
    recipe = BY_SLUG[slug]
    resources = context["resources"]
    lock_id = recipe.id.int % (2 ** 63 - 1)
    stage = "starting"
    async with resources.database.connect() as lock:
        acquired = await lock.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": lock_id})
        if not acquired:
            return {"status": "already_running", "track_id": str(recipe.id)}
        try:
            await job_stage(resources, recipe, "processing", stage, increment=True)
            async with AsyncSession(resources.database) as session:
                existing = await session.get(Track, recipe.id)
            if existing and existing.generation_version == recipe.version:
                intact = await asyncio.to_thread(objects_present, resources.storage, resources.settings.s3_bucket, existing.ingestion_metadata["objects"])
                if intact:
                    await job_stage(resources, recipe, "ready", "ready")
                    return {"status": "reused", "track_id": str(recipe.id)}
            with TemporaryDirectory(prefix="waveform-ingest-") as temporary:
                directory = Path(temporary)
                stage = "generating"
                await job_stage(resources, recipe, "processing", stage)
                source = await asyncio.to_thread(synthesize, recipe, directory)
                features = await asyncio.to_thread(extract_features, source)
                stage = "encoding"
                await job_stage(resources, recipe, "processing", stage)
                output = await asyncio.to_thread(encode_hls, source, directory)
                artwork(recipe, output)
                stage = "embedding"
                await job_stage(resources, recipe, "processing", stage)
                def embed():
                    return get_embedding_provider(resources.settings.model_directory).encode([recipe.description])[0].tolist()
                vector = await asyncio.to_thread(embed)
                stage = "uploading"
                await job_stage(resources, recipe, "processing", stage)
                objects = await asyncio.to_thread(upload, resources.storage, resources.settings.s3_bucket, recipe.prefix, output)
                if not await asyncio.to_thread(objects_present, resources.storage, resources.settings.s3_bucket, objects):
                    raise RuntimeError("Uploaded objects did not verify")
            reference = f"s3://{resources.settings.s3_bucket}/{recipe.prefix}"
            values = {
                "id": recipe.id, "title": recipe.title, "artist": "Waveform Originals",
                "album_art_url": reference + "artwork.svg", "hls_master_url": reference + "master.m3u8",
                "duration_ms": features["duration_ms"], "bpm": recipe.bpm, "key": recipe.musical_key,
                "valence": recipe.valence, "energy": recipe.energy, "acousticness": .05,
                "tags": [recipe.genre.lower(), *recipe.mood.split()], "embedding": vector,
                "embedding_model": MODEL, "embedding_version": VERSION, "generation_version": recipe.version,
                "ingestion_metadata": {"features": features, "objects": objects, "source": "original procedural synthesis", "recipe": recipe.slug, "renditions_kbps": [96, 192]},
            }
            async with AsyncSession(resources.database) as session, session.begin():
                statement = insert(Track).values(**values)
                await session.execute(statement.on_conflict_do_update(index_elements=[Track.id], set_={**{key: value for key, value in values.items() if key != "id"}, "updated_at": func.now()}))
                await session.execute(update(IngestionJob).where(IngestionJob.id == recipe.job_id).values(status="ready", stage="ready", error=None))
            return {"status": "ready", "track_id": str(recipe.id), "objects": len(objects)}
        except Exception:
            logging.getLogger("waveform.ingestion").exception("Ingestion failed for %s at %s", recipe.slug, stage)
            await job_stage(resources, recipe, "failed", stage, error=f"Could not finish {stage}; check worker logs and retry seed --repair.")
            if context.get("job_try", 1) < 3:
                raise Retry(defer=3 * context.get("job_try", 1)) from None
            raise
        finally:
            await lock.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": lock_id})


async def ingest_track(context, slug):
    # Connection acquisition/lock failures also need bounded retries, even when
    # the database is unavailable before a stage update can be persisted.
    try:
        return await _ingest_track(context, slug)
    except Retry:
        raise
    except Exception:
        if context.get("job_try", 1) < 3:
            raise Retry(defer=3 * context.get("job_try", 1)) from None
        raise
