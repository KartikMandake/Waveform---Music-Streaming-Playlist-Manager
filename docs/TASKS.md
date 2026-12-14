# Waveform task list

## Planning checkpoint

- [x] Read the complete supplied prompt and apply the Waveform naming override.
- [x] Audit framework, styling, state, routing, audio, data, auth, storage, and working-tree changes.
- [x] Choose Path A and record reuse/replacement boundaries.
- [x] Check Docker, Python, FFmpeg, and Make availability.
- [x] Flag offline speech, model warm-up, HLS signing, LLM deadlines, strict filters, and demo-auth limitations.
- [x] Write `IMPLEMENTATION_PLAN.md` with phases and acceptance criteria.
- [x] Obtain the approval explicitly requested in the supplied prompt.

## Phase 1: scaffold and health

- [x] Capture file-level clone provenance; preserve existing changes and secrets.
- [x] Move reusable React app into `apps/web` and adapt root scripts.
- [x] Scaffold Python 3.12 FastAPI modules and Arq worker package.
- [x] Add Dockerfiles, root Compose entry point, infrastructure Compose, health checks, and persistent volumes.
- [x] Add private MinIO bootstrap and nginx gateway.
- [x] Validate configuration and actual startup when Docker Desktop is running.
- [x] Present Phase 1 artifact and pause at checkpoint.

## Phase 2: ingestion and seed

- [x] Generate 12 original tracks and artwork; avoid unverified bundled media.
- [x] Encode two AAC HLS renditions and master/variant manifests.
- [x] Extract catalog features and pinned MiniLM embeddings.
- [x] Upload objects privately with job retries and idempotent ingest.
- [x] Add seed commands, demo readiness, and ingestion polling.
- [x] Verify media/vector output; present artifact and pause.

## Phase 3: complete backend and personalization

- [x] Add user/history/library/mood/playlist migrations and demo JWT identity.
- [x] Seed two users with different listening profiles, idempotently.
- [x] Implement home, search, saved library, settings, and append-only batched events with idempotency.
- [x] Implement owned playlist creation, rename/delete, track add/remove/reordering, and ordered/shuffled queues.
- [x] Implement mood parser ports, local rules/embedding anchors, optional bounded Gemini adapter, and AI rate limits.
- [x] Implement pgvector retrieval, configurable explainable reranking, history decay, cold start, cache invalidation and Redis fallback.
- [x] Verify real API behavior, isolation, migrations, ANN queries and resilience; save Phase 3 artifacts.

## Phase 4: complete music application interface

- [x] Implement responsive Home, Search, Library and playlist screens, with bottom navigation.
- [x] Add demo sign-in/profile selection, saved tracks, recent/resume and preferences dialog.
- [x] Add full playlist management: create, rename/delete, add/remove/reorder tracks, play and shuffle.
- [x] Integrate TanStack Query, Zustand queue/player state, authenticated API calls and event batching.
- [x] Finish HLS player controls, quality selection, expiry recovery, one Web Audio graph and band-energy extraction.
- [x] Connect typed mood to Play Waveform, queue and explanations in listener-friendly language.
- [x] Verify all journeys at mobile/desktop widths and present screenshots at the Phase 4 checkpoint.

## Phase 5: finish the entire app and release validation

- [x] Implement WebGL2 aurora shader, valence/energy palette mapping and ~1.5s OKLab interpolation.
- [x] Add reduced motion, no-WebGL fallback, and verify rendering performance.
- [x] Add opt-in browser speech through STTProvider, typed fallback and end-to-end voice/mood playback (provider callbacks simulated in automation; real API/playback).
- [x] Complete provider timeout/circuit tests, Redis fallback, rate limits, privacy/retention and internal observability/OTel.
- [x] Keep architecture/concept pages and request-trace panels out of the listener application.
- [x] Complete architecture/ADRs/scaling/tradeoffs/privacy docs, precision@k evaluation, demo walkthrough and provenance.
- [x] Run local unit/integration/end-to-end, clean startup, offline warm-start, security/isolation and keyboard/reduced-motion checks. Live cloud checks remain a separate gate below.
- [x] Finalize one-command setup, actual screenshots and the local completion report. No Phase 6 or 7 remains.

## Approved cloud deployment gates (within Phase 5)

- [x] Add free-tier Render static/API/Postgres/Key Value Blueprint; no hosted worker.
- [x] Add verified OIDC authorization-code/PKCE sign-in, strict origins and cross-origin audio handling.
- [x] Add signed API playlists with independently signed private R2 segment/artwork URLs.
- [x] Add locked Alembic startup migration, TLS URL normalization and one-command laptop ingestion.
- [x] Verify serving and ingestion recovery after a disposable cache restarts empty.
- [x] Add PR/main CI gates, exact-commit deploy hooks and schema validation.
- [x] Add operator deployment/rollback/cost guidance and real-session live smoke script.
- [ ] Configure actual Render/R2/identity accounts and secrets; do not provision paid resources without approval.
- [ ] Activate GitHub deployment environment, deploy the validated commit and record live login/playback smoke results.
