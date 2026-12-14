# Waveform implementation plan

Status: Phases 1–4 complete; Phase 5 local release validated with deployment code prepared. Live cloud activation remains dependent on account credentials and identity registration. The latest approved [deployment plan](deployment-plan.md) supersedes the earlier Neon/single-origin hosting notes below with Render static/API/Key Value, Neon Postgres, Google OIDC and private AWS S3. Scope remains: no architecture/concept pages in the product.

## Hosting budget update

The user requires a free database hosting option. Amazon RDS is excluded from the default deployment plan. Keep local Docker PostgreSQL/pgvector as the working default, with no managed-database subscription. For a public demo, target Neon Free PostgreSQL with pgvector, subject to its storage/compute/transfer limits; hosted connection configuration and migration must be verified against a real project before claiming deployment. See [Neon pricing](https://neon.com/pricing) and [pgvector support](https://neon.com/docs/extensions/pgvector).

This choice changes the database host rather than the application schema. No hosted database has been created or connected. AWS S3, API/worker hosting and Redis are separate cost decisions: a free database does not make the entire cloud stack free. Preserve local MinIO/Redis and keyless AI as the zero-subscription default; Phase 5 deployment guidance must identify free-tier limits and avoid paid AWS defaults. Development still ends at Phase 5.

## Render hosting preference

The user prefers Render for the publicly usable app. Phase 5 will prepare a Docker-based Render Web Service deployment serving the built React frontend and FastAPI under one origin, with Neon PostgreSQL/pgvector externally. This is a deployment target, not an already configured or published service. Validate process/port routing, model memory and cold-start behavior, migrations, health checks, secrets and verified authentication before claiming readiness.

Keep durable media in private external S3-compatible storage; never depend on the Render service filesystem for uploads or database persistence. The storage provider and its free allowance remain to be selected and verified. Render Key Value can be evaluated for cache/rate limits; compatibility and free-plan behavior must be checked for any broker use. For a $0 public demo, pre-generate and ingest the demo catalog through an offline/operator job, disable startup auto-seeding, and adapt readiness so an intentionally absent always-on ingestion worker does not block serving. An always-on Render Background Worker is a paid service type; do not include it as a free default.

Render Free Web Services sleep after 15 minutes without inbound traffic and lose local filesystem changes on restart/redeploy. Render explicitly advises against Free instances for production applications. Therefore a free public demo is the budget target; reliable always-on production requires an explicit hosting-budget decision. Static delivery of React itself is production-compatible, while its dynamic features come from the API and durable services. See [Render free-service limits](https://render.com/docs/free) and [Web Services](https://render.com/docs/web-services). Hosting choice alone does not complete production authentication, backup/restore, security, monitoring or load verification. All deployment preparation stays within Phase 5.

## 1. Existing clone audit

| Area | Current implementation | Evidence and reuse decision |
| --- | --- | --- |
| Framework and language | React 18, TypeScript 5.6, Vite 5 | `frontend/package.json`; retain and move to `apps/web`. |
| Styling | Tailwind 3, dark zinc/emerald palette, Radix-based UI primitives, Lucide icons | Retain UI primitives and styling conventions; adapt to the 390px mobile layout. |
| Client state | Zustand player, music, auth, and chat stores | Retain queue/player concepts; remove Socket.IO coupling and move server state to TanStack Query. |
| Routing | React Router 6 | `frontend/src/App.tsx`; retain routing for Home, Search, Library and playlist details. Architecture/concept routes are excluded by the updated scope. |
| Playback | HTMLAudioElement with direct `audioUrl` assignment, play/pause/next/previous, seek and volume controls | `frontend/src/layout/components/AudioPlayer.tsx` and `PlaybackControls.tsx`; replace source management with HLS and attach a single Web Audio graph. |
| Data | Axios calls to the Express API; Mongoose/MongoDB song and album records; local sample files | `frontend/src/lib/axios.ts`, `useMusicStore.ts`, and `backend/src`; replace with FastAPI/Postgres. No Spotify Web API or playback SDK integration found. |
| Existing keyless preview | Development-only `LocalPreview.tsx`, static track metadata, bundled MP3/image assets | Useful UI reference, but replace with the full keyless application and generated audio. |
| Auth and real time | Clerk, Socket.IO presence/chat | Remove from the new runtime; use email-only demo JWT and polling for ingestion status. |
| Storage | Locally modified Express backend now uses private AWS S3 uploads and presigned GET URLs | Preserve this work in the legacy backend during migration. New runtime uses local MinIO and a configurable S3-compatible adapter for production AWS. |
| Branding | Visible app name is already Waveform; old Spotify assets and original attribution remain | Keep Waveform. Remove old logos, screenshots containing branding, and unverified audio/artwork from the new app; retain historical source acknowledgement in documentation. |
| Existing changes | Backend S3 changes, local preview, and environment configuration are not all committed | Preserve current work and local secrets. Do not reset the working tree or modify the remote branches during planning. |

**Chosen path: Path A (reuse).** This is a React/Vite clone that plays files, so a full frontend rewrite is unnecessary. Reuse suitable components, Tailwind styles, routing, and player state. Replace the home experience, API integration, authentication, media source, and server-state ownership. The desktop sidebar may become a responsive desktop variant; mobile navigation becomes bottom tabs.

## 2. Naming and scope

- Product name everywhere: **Waveform**. Use “Play Waveform” and “Tune into your waveform” in the interface.
- Retain `/aura/play`, `current_aura_state`, and other explicitly requested API/schema names as technical contracts; explain the case-study terminology in the docs. They are not visible product branding.
- Deliver an AI mood-driven music application prototype, with no paid keys required. Technical documentation stays outside the listener experience.
- The new default runtime supersedes the current Express/MongoDB/Clerk stack. Do not migrate, erase, or write to the user's existing Atlas database. Preserve `backend/.env` privately as legacy configuration; new local services get separate configuration.
- MinIO is the local S3-compatible object store; production AWS S3 remains an adapter option. Do not provision billable cloud resources.

## Scope updates after approval

- Remove the `/architecture` page, visible request traces, system-design panels and concept pages from the application. Keep technical documentation and internal observability outside the listener experience.
- Phase 2 brings forward only catalog/job migrations and a playable catalog to validate generated media. Remaining schemas and personalization stay in Phase 3.
- Add playlist tables and authenticated ownership/ordering APIs in Phase 3. Add create/rename/delete, add/remove/reorder tracks, and playlist play/shuffle interfaces in Phase 4.
- Use original generated audio; an external music dataset is unnecessary for the demo. Execute the pinned MiniLM model via its CPU ONNX adapter; record the quantized model/version explicitly.

## 3. Feasibility issues and resolutions to approve

1. **Docker engine is currently unavailable.** Docker CLI and Compose are installed, but the Docker Desktop Linux engine pipe is absent. Python 3.12 and FFmpeg are installed. Scaffold and static checks can proceed after approval; real Compose health checks require Docker Desktop to be running. No running-app screenshot will be claimed before the app actually runs.
2. **Offline does not mean a first installation without downloads.** Docker images, Python/npm dependencies, and MiniLM weights must be downloaded or preloaded once. Pin the embedding model revision and cache/bundle it at image build time; runtime inference must use local files only. Show warm-up/ingestion readiness honestly. A missing model must produce an actionable setup error, not fake semantic vectors.
3. **Browser speech recognition is not uniformly offline.** Some browsers send audio to a browser-vendor service. Typed input is the guaranteed offline path; microphone use is explicit opt-in with disclosure. Detect unsupported or unavailable recognition and preserve the text input. Do not persist raw microphone audio in Waveform.
4. **Signing only an HLS master URL is insufficient.** Variant playlists and media segments also need access. Return a signed, expiring same-origin media URL; validate a scoped track token on every playlist/segment request, rewrite playlist child URLs to carry that scope, and fetch private objects through the development media gateway. Nginx is the CDN stand-in. Document production CDN signed cookies/tokens as the equivalent seam.
5. **The 1500ms LLM budget includes retries.** Treat it as one total deadline, including a maximum of one retry. On timeout/provider/schema failure, open a bounded circuit and use the local parser with `degraded: true`. Having no Gemini key is the normal local mode, not a simulated provider outage. Confirm Gemini model availability when implementing the optional adapter.
6. **Twelve tracks may be exhausted by hard filters.** Retrieve up to 200 eligible candidates. If strict tempo/recent exclusions yield no tracks, return a clear empty queue and adjustment hint; do not silently bypass hard filters. Tune generated track coverage and demo moods to produce useful queues.
7. **Scaling thresholds are measurements, not guarantees.** Treat ~10M vectors as a review trigger; use filtered ANN latency, recall, working-set memory, and write load to decide when to extract a vector store.
8. **Current media licensing is unverified.** Generate all demo audio and artwork. The requested Spotify rejection ADR will discuss verified technical limitations and cite applicable official terms when written, without inventing a blanket licensing conclusion.
9. **Make is not installed on this Windows host.** Include the requested `make seed` target and an equivalent `docker compose exec api python -m waveform.seed` command for PowerShell.
10. **Demo identity is not production authentication.** Email-only JWT login is intentionally local/demo-only; document the production replacement and bind development services to local interfaces by default.

## 4. Target repository and runtime

```text
apps/
  web/                     reused React/Vite frontend, adapted to Waveform
  api/
    waveform/
      auth/ catalog/ library/ history/ recommend/ mood/
      core/                config, database, storage, cache, tracing
    alembic/ tests/
  worker/                  Arq jobs: generate/extract, encode HLS, embed, ingest
infra/
  docker-compose.yml       api, worker, postgres, redis, minio, web, nginx
  nginx/ minio/            gateway config and idempotent bucket bootstrap
docs/
  IMPLEMENTATION_PLAN.md TASKS.md CHANGELOG-FROM-CLONE.md
  architecture.md scaling.md tradeoffs.md demo-script.md privacy.md
  adr/ artifacts/
compose.yaml               root entry point so `docker compose up` works
Makefile                   seed and useful development commands
README.md                  fewer than five setup commands
```

Preserve the existing Express backend as a clearly marked legacy implementation during migration. It is not part of the default Compose runtime. Keep the original archive ignored; do not duplicate secrets or dependencies into the new frontend. Create a file-by-file provenance manifest before moving files, recording kept, modified, created, and removed files, then update it per phase.

The API is one async FastAPI application with explicit module boundaries. Arq runs offline ingestion as a separate worker, not as request-path microservices. Postgres 16/pgvector holds all durable application data and 384-dimensional embeddings. Redis holds expiring queue/recent state, recommendation cache, rate-limit counters, and worker jobs; database history is authoritative on cache misses/outages.

The web application uses one audio element, hls.js/native Safari HLS, one reusable MediaElementAudioSourceNode, and an AnalyserNode with fftSize 2048. A raw WebGL2 shader consumes bass/mid/high energy and palette uniforms. Request rendering and audio events stay separate from shader animation; respect reduced motion and clean up resources on unmount.

## 5. Phased implementation and acceptance gates

Stop after each phase and present its actual artifact and validation results. The current checkpoint is Phase 4; one final development phase remains.

| Phase | Implementation | Acceptance and artifact |
| --- | --- | --- |
| 1: scaffold and health | Capture provenance; move reusable frontend into `apps/web`; create Python API/worker packages, pinned Dockerfiles, Compose, health/readiness checks, volumes, MinIO bootstrap, nginx, example environment config, and root command. | Validate Compose config and service dependencies. When Docker is available, start containers and verify API and infrastructure health. Artifact: phase-1 report, initial architecture diagram, actual health output. |
| 2: ingestion and seed | Arq jobs generate 12 distinct original ambient/electronic tracks with FFmpeg; extract reproducible features, make artwork and 96k/192k AAC HLS variants, calculate versioned MiniLM vectors, upload private media, and report job status via polling. Seed command is idempotent and avoids destructive re-seeding. | Check manifests, both variants, segment duration, object privacy, vector dimension/model metadata, retry/idempotency, and job recovery. Artifact: seed report and real player-independent media checks. |
| 3: backend completion | Finish migrations, demo JWT users/history, library/settings, owned ordered playlists, search/home, mood adapters, rate limits, filtered retrieval, explainable reranking, cache invalidation and Redis fallback. | Real API tests for ownership, deduplication, privacy, personalized/cold queues, ANN usability and outages; save Phase 3 artifacts. |
| 4: complete listener interface | Build responsive Home/Search/Library/playlist screens, profile selection, settings, all playlist editing/play/shuffle flows, Zustand/TanStack integration, HLS quality/expiry/resume, batching and Web Audio analyser. | Verify every music journey at 390px and desktop; show actual screenshots and pause. |
| 5: finish and validate entire app | Complete WebGL2/OKLab visualizer, opt-in voice and typed mood flow, provider/circuit/resilience behavior, internal OTel/observability, privacy retention, all ADR/scaling/tradeoff/evaluation/demo docs, provenance and final release tests. | Complete unit/integration/end-to-end, accessibility, clean start and offline warm-start checks; deliver final screenshots/recording and completion report. No additional development phase remains. |

## 6. Data, APIs, and correctness details

- Alembic creates the requested users, tracks, listening_events, user_tracks, and mood_sessions tables. Use UUID identifiers, validated event types, foreign keys, a composite library key, JSONB mood/preferences, explicit vector model/version, cosine HNSW, and `(user_id, occurred_at DESC)` event indexes.
- Add an idempotency record/unique key scoped to user and batch, with a payload fingerprint so a reused key with a different payload is rejected. Insert batches transactionally and update cache only after commit.
- Implement the listed routes exactly: `/auth/login`, `/home`, `/tracks/search`, `/mood/parse`, `/aura/play`, `/events`, `/library/{track_id}`, `/tracks/{id}/stream`, and `/healthz`. `/library/{track_id}` PUT accepts saved/unsaved state; add a documented library-list endpoint for the Library page.
- Home uses one aggregated request for counts, recents, and recommendations. Ingestion status uses polling with clear ready/error states, not a WebSocket.
- Retrieval applies hard tempo/recent filters to cosine ANN candidates. Normalize the mood distance term to a documented 0..1 scale. Keep the specified 0.45/0.25/0.20/0.10 weights in config, use a 14-day half-life for history affinity, and return every contribution including skip penalty.
- Cold start uses the documented popularity/mood policy; seed histories demonstrate personalization without requiring a real account.
- Recommendation cache keys include user, mood bucket, query/filters, catalog embedding version, and history/library revision; use a short TTL so saved/skip actions invalidate stale personalization.
- Redis outage falls back to authoritative Postgres reads and direct ranking. For rate limiting, document and test a bounded local fallback rather than silently disabling limits. Offline ingestion is visibly unavailable until its Redis broker recovers; do not pretend it succeeded.
- The embedding port exposes 384-dimensional local MiniLM vectors; MoodParser is a separate port using rules and embedding anchor similarities. Pin model revision and embedding_version. Document CLAP's different dimensions as a schema/index migration, not a drop-in swap.
- Voice transcript/recognition duration can be supplied with the request trace; never label a fabricated server duration as real STT time. Cache hits, fallback providers, and skipped stages are explicitly marked.
- JWTs identify seeded demo users; enforce ownership on library/history, cap input/batch sizes, allowlist CORS origins, and keep all cloud/API secrets out of the browser and artifacts.

## 7. ADRs and presentation documents

Write focused ADRs covering frontend reuse and client rendering; Python modular monolith and service extraction; Arq worker; Postgres/pgvector with migration thresholds; Redis roles and outage semantics; MinIO/S3, HLS, CDN and scoped signing; audio graph and WebGL; mood palettes; browser speech and typed fallback; parser adapters and deadline/circuit breaker; MiniLM/CLAP versioned embeddings; retrieval/reranking and cold start; schema/history/idempotency; demo JWT auth; REST/polling; observability; privacy/rate limits; and Spotify integration rejection with cited terms.

Scaling calculations must state assumed duration, completion rate, event multiplicity, peak factor, storage/replication overhead, and bitrate mix. Start from 1M DAU x 30 plays/day = 30M plays/day (~347 plays/second average). Calculate actual event rate from events per play, audio egress per rendition, annual event storage, vector payload plus HNSW overhead, and bottleneck/fix at 10x and 100x. Distinguish calculations from benchmark results.

## 8. Validation and artifact policy

- Backend unit coverage: rule/anchor MoodParser, LLM timeout/schema/circuit fallback, explainable reranker and decay, event deduplication, signing and scope/expiry.
- Frontend unit coverage: palette mapping, OKLab interpolation, analyser bands, and queue transitions where they affect user behavior.
- Integration coverage: `/aura/play` with real pgvector retrieval and seeded histories; Redis available/unavailable; actual HLS manifests and segments with valid/invalid/expired tokens.
- End-to-end coverage: demo login, mood-to-queue, audio playback/seek/resume, library changes, internal request traces, viewport responsiveness, and no-key startup.
- Offline eval: precision@k over a synthetic labeled set with explicit limitations, deterministic seeds, and raw results saved to an artifact. Do not present synthetic quality as real-world validation.
- Save phase reports in `docs/artifacts/`; save screenshots only from a real running app. Never capture `.env`, credentials, tokens, or private Atlas data.

## References checked during planning

- [Browser SpeechRecognition availability and remote processing](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)
- [MiniLM model card and 384-dimensional output](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [AWS HLS manifest signing example](https://github.com/aws-samples/amazon-cloudfront-protecting-hls-manifest-with-signed-url)

## Approval checkpoint

The supplied prompt explicitly says: “First produce an implementation plan and wait for my approval.” This document completes the audit and plan checkpoint. Approval authorizes Phase 1, including repository scaffold and Compose health checks. Later phases retain the prompt's requested stop-and-show-artifact checkpoints.

## Five-phase delivery revision

The user requested a maximum of five phases total. Phases 1 and 2 remain completed. Phase 3 completes the backend including owned playlists, personalization and mood services. Phase 4 completes all listener screens, playlist UI and the player/analyser. Phase 5 combines the original visualizer, voice integration, internal observability, documentation and final validation work. The former Phases 6 and 7 are absorbed into Phase 5; no feature is deferred beyond Phase 5. The current actionable checklist is `TASKS.md`. Architecture and concept pages remain excluded from the product.
