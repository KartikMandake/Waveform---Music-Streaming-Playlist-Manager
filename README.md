# Waveform

A local prototype of a mood-driven music player, adapted from an existing React music app. The product name stays **Waveform**.

**Current checkpoint: Phase 5 local release validated; cloud activation pending account configuration.** The listener includes Home/Search/Library, playlists, mood playback, an audio-reactive WebGL aurora, reduced-motion/CSS fallbacks, opt-in browser speech, privacy controls and HLS expiry recovery. Render/AWS S3 deployment configuration and GitHub Actions are included. Public OpenID Connect sign-in is implemented; its real provider registration and live cloud smoke checks remain required. The listener app has no architecture or concept pages.

## Start locally

Prerequisites: Docker Desktop running in Linux-container mode, Docker Compose 2.20+ and free space on the drive containing Docker's disk image. The first build downloads images, dependencies and checksum-verified MiniLM weights, and compiles pinned MinIO source. No paid API keys or environment-file copy is required. Runtime inference and music generation work locally after this initial build.

```powershell
docker compose up
```

Open **http://localhost:4173**. API docs: **http://localhost:4173/api/docs**. Dependency checks: **http://localhost:4173/api/readyz**. Only the gateway is exposed, bound to loopback.

The first start applies catalog migrations and automatically queues 12 original compositions. Tracks become visible as the worker finishes them. Audio and artwork are generated locally; no external music dataset or unverified recordings are included.

Stop with **Ctrl+C**, or `docker compose down` after running detached. Named volumes retain local data. After code changes, use `docker compose up --build`.

Optional settings are listed in [.env.example](.env.example). For another port in PowerShell, set `$env:WAVEFORM_PORT=4174` before starting Compose. Example credentials are local-only defaults.

**Hosting:** local PostgreSQL has no hosting subscription. The approved cloud target is Render static/API/Key Value, Neon Postgres and private AWS S3, with laptop-only ingestion. The Blueprint selects free Render resources; Neon Free has monthly compute, storage and transfer limits, and AWS S3 follows your AWS account's Free Plan / standard S3 pricing. No Render service has been created. See [deployment setup and rollback](docs/deployment.md) and [audited costs](docs/deployment-plan.md) before provisioning.

## Repository

| Path | Purpose |
| --- | --- |
| `apps/web` | Reused React 18 / TypeScript / Tailwind / Zustand frontend |
| `apps/api` | Python 3.12 FastAPI modular monolith |
| `apps/worker` | Separate Redis/Arq offline worker |
| `infra` | Compose, nginx, Postgres initialization and private MinIO bootstrap |
| `backend` | Preserved legacy Express/MongoDB/S3 backend, excluded from the new runtime |
| `docs` | Plan, provenance, architecture and phase artifacts |

The new stack does not load `backend/.env` or connect to the configured Atlas database. Credentials stay private. Unverified bundled audio/artwork and old branding assets are preserved in ignored local `.legacy-media/`, outside the served app. The served demo uses original generated media.

## Checks and development

Run `python scripts/check_phase1.py` against a healthy Compose stack. Add `--resilience` to temporarily stop this project's Redis and verify liveness/readiness recovery. These checks never report mocked infrastructure as live.

For API unit tests: create a Python 3.12 virtual environment, install `apps/api/requirements-dev.txt`, set `PYTHONPATH=apps/api`, then run `python -m pytest apps/api` from the root. For the frontend: `npm ci --prefix apps/web`, then `npm run build`.

For UI-only development, `npm run dev` starts Vite on port 5173 and proxies `/api` to the Compose gateway. `WAVEFORM_DEV_API_TARGET` can point it to a host-run API. The standalone page correctly shows unavailable dependencies when infrastructure is stopped.

To seed again: `make seed`, or `docker compose exec api python -m waveform.seed --wait` in PowerShell. Ready tracks are skipped. To verify and restore missing generated objects, use `docker compose exec api python -m waveform.seed --repair --wait`. Existing IDs and creation times are preserved; no destructive re-seeding is performed.

Phase 2 checks: `python scripts/check_phase2.py`. Add `--repair` to exercise missing-object recovery on one generated segment. Browser playback checks/screenshots: `python scripts/capture_phase2.py` (requires Playwright and Chrome). Technical details, provenance and model/audio licensing are in [the ingestion guide](docs/INGESTION.md).

Phase 3 checks: `python scripts/check_phase3.py`; add `--resilience` to verify Redis outage and recovery. The [backend API guide](docs/BACKEND_API.md) documents login, playlist editing, events and mood requests. Local demo emails are `calm@waveform.local` and `energy@waveform.local`; these demonstrate different listening profiles. Email-only login is local demo authentication. No Gemini key is needed.

Phase 4 browser checks: `python scripts/check_phase4_browser.py` and `python scripts/check_phase4_player.py`. See [the listener guide](docs/LISTENER.md) for profiles, playlists, mood consent and player settings. These checks use real services and require Python Playwright and Chrome.

## Final validation and deployment

`render.yaml` and `.github/workflows/deploy.yml` define the approved deployment. Follow [docs/deployment.md](docs/deployment.md) to register identity, configure private R2/CORS, set service secrets, and enable exact-commit gated releases. Paid provisioning and data deletion require approval. Keep local/cloud credentials separate.

Final checks include `python scripts/check_phase5_browser.py`, `python scripts/check_phase5_privacy.py`, `python scripts/check_redis_reset.py`, `python scripts/check_api_memory.py`, and `node scripts/check_listener_math.mjs`. Use `python scripts/smoke_live.py --demo --browser` locally; use a real dedicated identity session and actual service origins for live cloud smoke. The final [release report](docs/artifacts/phase-5-report.md) records evidence and remaining gates.

## Docker storage on this machine

The initial build hit a full C: drive. At the user's request, Docker's data disk was copied to `D:\DockerDesktopWSL`, verified with SHA-256, and configured as Docker Desktop's storage location before the old verified copy was removed. Docker restarted with its existing containers intact. No images or volumes were pruned. See the [Phase 1 report](docs/artifacts/phase-1-report.md) for runtime validation.

## Presentation artifacts

- [Implementation plan and audit](docs/IMPLEMENTATION_PLAN.md)
- [Task list](docs/TASKS.md)
- [Architecture and current/target diagrams](docs/architecture.md)
- [File-by-file provenance](docs/CHANGELOG-FROM-CLONE.md)
- [Phase 1 report](docs/artifacts/phase-1-report.md)
- [Phase 2 report and screenshots](docs/artifacts/phase-2-report.md)
- [Phase 3 backend report and validation](docs/artifacts/phase-3-report.md)
- [Phase 4 listener report and screenshots](docs/artifacts/phase-4-report.md)

## Source acknowledgement

Adapted from the supplied Realtime Spotify Application archive. Its documentation is preserved in [docs/ORIGINAL_README.md](docs/ORIGINAL_README.md). The app uses Waveform branding and generated audio; historical attribution remains in documentation.
