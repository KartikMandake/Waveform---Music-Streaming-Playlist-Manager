# Waveform offline worker

Run as a separate Arq process with `arq waveform_worker.settings.WorkerSettings`. Compose builds the `worker` target in `apps/api/Dockerfile`, sharing pinned Python dependencies and the API's infrastructure adapters while keeping the worker process separate.

The worker publishes a Redis heartbeat every five seconds, executes `probe_job` for infrastructure verification, and runs `ingest_track` jobs for original synthesis, measured features, dual-rendition HLS, local MiniLM vectors and verified private uploads. Job state is durable in Postgres; duplicate work is guarded by Redis IDs and advisory locks. See `docs/INGESTION.md`.
