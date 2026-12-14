from arq.connections import RedisSettings
from arq import func

from waveform.core.config import get_settings
from waveform.core.resources import Resources
from waveform_worker.ingestion import ingest_track


async def startup(context):
    context["resources"] = Resources(get_settings())


async def shutdown(context):
    await context["resources"].close()


async def probe_job(context):
    """A real broker round-trip check; ingestion jobs are added in Phase 2."""
    return {"status": "ok", "worker": "waveform"}


class WorkerSettings:
    functions = [probe_job, func(ingest_track, keep_result=0, max_tries=3, timeout=300)]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url.get_secret_value())
    queue_name = "waveform:ingestion"
    health_check_interval = 5
    health_check_key = "waveform:worker:health"
    max_jobs = 2
    job_timeout = 300
    max_tries = 3
