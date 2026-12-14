# Phase 1: scaffold and health checks

Status: complete. The full Compose stack is running at http://localhost:4173. Paused at the requested checkpoint before Phase 2.

## Implemented

- Reused the React/Vite frontend in `apps/web`, retaining its primitives, styles and legacy components for later adaptation.
- Added a keyless Phase 1 landing page that displays real API/dependency health. It does not claim music or AI features are already implemented.
- Created Python 3.12 FastAPI boundaries for auth, catalog, library, history, recommend and mood, plus shared infrastructure adapters.
- Added separate Arq worker process, a real probe job, and expiring Redis heartbeat.
- Added root one-command Compose entry point and service definitions for API, worker, Postgres/pgvector, Redis, private MinIO, static web, gateway and one-shot bucket bootstrap.
- Added liveness/readiness separation, request IDs, JSON request logs, CORS allowlists, pgvector initialization, named volumes and private storage bootstrap.
- Captured a 151-file pre-migration baseline and a generated file-by-file provenance report.
- Preserved the legacy backend and private environment configuration. No Atlas data was changed. Removed unverified media and old logo assets from the served app while preserving them locally.

## Verification results

| Check | Result |
| --- | --- |
| `docker compose config --quiet` | Passed; eight services including one-shot bootstrap |
| API unit tests | 12 passed; readiness/liveness, request IDs, CORS, private bucket bootstrap and dependency error redaction |
| Frontend TypeScript/production build | Passed; Phase 1 main bundle approximately 176 kB before gzip |
| Python source syntax | Passed |
| Worker health-check configuration | Supported by installed Arq version |
| Real Postgres, pgvector, Redis and MinIO checks | Passed; pgvector 0.8.1, Redis PONG, MinIO live |
| Fresh nginx image configuration | Passed |
| Legacy environment files | Preserved and ignored by Git |
| Docker storage relocation | Checksum-verified; Docker restarted from D: and pre-existing containers were retained |
| Full `docker compose up -d --build --wait` | Passed; all seven long-running services healthy; bucket bootstrap exited successfully |
| Real HTTP/broker/storage/resilience checks | 11 passed, saved in `phase-1-runtime-checks.json` |
| Desktop browser | 1440px viewport; all services ready; no page errors or horizontal overflow |
| Mobile browser | 390px viewport; all services ready; no page errors or horizontal overflow |

The live checks exercised the web gateway, API liveness/readiness, request IDs, OpenAPI/Swagger, a real Arq job, private object upload/signed read/anonymous denial/deletion, API liveness during a Redis outage, readiness failure during the outage, and recovery after Redis restarted. The temporary test object was removed. The unit tests use mocked infrastructure; the runtime checks used the real local services.

## Screenshots and machine-readable artifacts

- [Desktop screenshot](phase-1-desktop.png)
- [390px mobile screenshot](phase-1-mobile.png)
- [Runtime check results](phase-1-runtime-checks.json)
- [Browser check results](phase-1-browser-checks.json)
- [Final service state](phase-1-services.json)
- [File-level provenance](../CHANGELOG-FROM-CLONE.md)

The screenshots show the Phase 1 infrastructure page, not the final music experience. Playback, generated media, recommendation endpoints, visualizer, and the live architecture screen are future phases. The seed command explicitly reports that ingestion is not implemented. Swagger's default interactive assets still use a CDN; local asset bundling is part of the final offline-demo validation.

## Environment issue resolved during this phase

The first image build hit a full C: drive, causing Docker I/O and read-only errors. The user requested moving Docker storage to D:. The 10.2 GiB data disk was copied and SHA-256 verified before removing its old copy, and Docker Desktop was configured to use `D:\DockerDesktopWSL`. Existing containers resumed healthy. No Docker data reset or global pruning was used. See [the relocation record](docker-storage-migration.md).

The originally configured MinIO registry tag returned 401. The service now builds the requested MinIO implementation from a pinned official source release and includes its upstream license. Its community source is archived; this is explicitly a local prototype dependency. Full first build requires downloads; warm runs use cached images.

## Next checkpoint

Phase 2 adds generated original tracks, FFmpeg HLS, feature extraction, versioned embeddings and idempotent seed/ingestion. Those features are deliberately absent from Phase 1. The supplied prompt requires a stop and artifact at each phase.
