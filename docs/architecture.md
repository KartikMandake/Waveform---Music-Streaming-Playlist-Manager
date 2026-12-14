# Waveform architecture

## Phase 5 current release architecture

The local listener, shader, speech boundary, privacy controls and backend are implemented. The cloud topology below is configured and locally validated at its adapter boundaries; live account registration and deployment remain pending. Earlier sections preserve phase-specific checkpoints.

```mermaid
flowchart LR
    Listener[Browser: React, HLS, Web Audio, WebGL] --> Static[Render static site]
    Listener --> API[Render Docker API]
    Listener --> Identity[Google or RS256 OIDC provider]
    API --> Identity
    API --> DB[(Render Postgres and pgvector)]
    API --> Cache[(Render Key Value)]
    API --> R2[(Private Cloudflare R2)]
    Listener -->|Expiring signed segment URLs| R2
    Laptop[Laptop-only Arq operator] --> DB
    Laptop --> Cache
    Laptop --> R2
    CI[GitHub Actions validation] -->|Exact checked commit| Static
    CI -->|Exact checked commit| API
```

The browser sends JSON/API requests to a build-time configured HTTPS API origin. The API returns absolute scoped playlist URLs and individually presigned R2 segment/artwork URLs. Strict API/R2 CORS and anonymous media loading preserve analyser access. Local defaults retain same-origin nginx `/api` routing and private MinIO proxy delivery.

OIDC code/PKCE exchange verifies the provider's RS256 token and issues a bounded app session. Inference is serialized per API process by default to preserve 512 MB headroom. Postgres owns all durable user state; Redis loss can degrade ranking/limits but cannot erase libraries or queues. The laptop operator reconstructs/verifies catalog jobs after queue loss without a hosted worker. Independent retention and internal spans do not introduce technical panels into the listener. See [deployment](deployment.md), [privacy](privacy.md) and [release evidence](artifacts/phase-5-report.md).

## Phase 1: implemented foundation

```mermaid
flowchart LR
    Person[Listener / presenter] --> Browser[React 18 + Vite SPA]
    Browser --> Gateway[Nginx development gateway]
    Gateway --> Web[Static web container]
    Gateway --> API[FastAPI modular monolith]
    API --> PG[(Postgres 16 + pgvector)]
    API --> Redis[(Redis)]
    API --> MinIO[(Private MinIO bucket)]
    Worker[Separate Arq worker] --> Redis
    Bootstrap[Idempotent bucket bootstrap] --> MinIO
    API -. worker heartbeat via Redis .-> Redis
```

The API exposes liveness, dependency readiness and OpenAPI. The worker executes an infrastructure probe and publishes a heartbeat; ingestion is not implemented yet. The web page shows actual readiness results. The six product module boundaries exist, with no placeholder business endpoints claiming to work. Runtime validation is recorded separately from implementation status.

| Component | Role | Local exposure |
| --- | --- | --- |
| nginx | Same-origin gateway; production CDN stand-in | `127.0.0.1:4173` (override `WAVEFORM_PORT`) |
| web | Compiled React SPA with reused primitives/styles | Compose network only |
| api | Async modular monolith; `/healthz`, `/readyz`, `/docs` | `/api/*` through gateway |
| worker | Offline Arq process; broker probe and heartbeat | No HTTP listener |
| postgres | Durable data and vector store | Compose network only |
| redis | Broker, future session/cache/rate-limit state | Compose network only |
| minio | Private S3-compatible object store | Compose network only |
| minio-init | One-shot bucket bootstrap | No HTTP listener |

Postgres, Redis and object storage use named volumes. Routine `docker compose down` preserves them. Liveness is independent of database/cache availability; `/readyz` returns 503 if a required dependency is unavailable. Recommendation-specific fallback arrives with its API module.

Settings use a separate `WAVEFORM_` prefix and do not load `backend/.env`. Postgres replaces MongoDB for this prototype; no Atlas data is migrated or modified. The legacy backend and environment files are excluded from Docker build context.

## MinIO distribution and CORS

The requested MinIO community repository is archived, and its registry image returned 401 during validation. Compose therefore builds the pinned official source release `RELEASE.2025-09-07T16-13-09Z` with the Go module checksum system. The runtime includes the upstream license. This adds initial build time. It is a local prototype dependency; production storage uses the S3-compatible adapter seam.

Community MinIO uses the server-wide `MINIO_API_CORS_ALLOW_ORIGIN` allowlist rather than per-bucket PutBucketCors. Bootstrap checks anonymous allow policies and never grants public access. No MinIO port is published. Example credentials are local-only and must not be used in production.

## Target architecture: later phases

```mermaid
flowchart LR
    User[Listener] --> SPA[Waveform player + WebGL2 + mood input]
    SPA --> Edge[Nginx locally / CDN in production]
    Edge --> API[FastAPI modular monolith]
    Edge --> Media[Scoped HLS media gateway]
    API --> Modules[auth / catalog / library / history / recommend / mood]
    Modules --> DB[(Postgres + pgvector HNSW)]
    Modules --> Cache[(Redis: cache / queue / limits)]
    Worker[Arq ingestion worker] --> Cache
    Worker --> FFmpeg[Generated audio + FFmpeg HLS]
    Worker --> MiniLM[Local versioned MiniLM embeddings]
    Worker --> DB
    FFmpeg --> Object[(MinIO locally / S3 or R2 in production)]
    Media --> Object
    Modules -. optional bounded adapter .-> Gemini[Gemini mood parser]
    Modules --> Local[Rules + embedding anchor parser]
```

This is a roadmap, not a claim that all boxes are implemented. A signed master playlist alone does not authorize its children; the gateway will enforce a scoped token for variants and segments too.

## References

- [Compose include path resolution](https://docs.docker.com/reference/compose-file/include/)
- [MinIO official source and distribution](https://github.com/minio/minio)
- [MinIO Community API limitations](https://github.com/minio/minio/blob/master/docs/minio-limits.md)
- [Arq worker health checks](https://arq-docs.helpmanual.io/)


## Phase 3 implemented state

The worker now generates and ingests twelve original tracks, private two-quality HLS media, artwork, reproducible features and versioned MiniLM vectors. The listener interface plays this catalog. The API now implements local demo identity, preferences, saved tracks, owned ordered playlists, append-only idempotent events, home/search, mood parsing and personalized recommendations.

Postgres is authoritative for history, ownership and selected mood/queue. Redis holds expiring derived data and rate limits; database ranking, durable queues and local limits remain available during Redis outages. Cached queue timestamps must match durable state. Signed media authorizes master, variant and segment requests. HNSW retrieval and the local model execute in real runtime checks.

The earlier Phase 1 diagram above records the scaffold checkpoint. The target diagram's backend and ingestion paths are now implemented; the complete listener interface arrives in Phase 4 and WebGL/voice/final validation in Phase 5. Technical diagrams remain documentation only. See [backend contracts](BACKEND_API.md) and [Phase 3 validation](artifacts/phase-3-report.md).


## Phase 4 implemented listener

Home, Search, Library and owned playlist screens now use the Phase 3 APIs through TanStack Query. Zustand owns session and queue/player state. A persistent audio element outside route content supports native HLS or lazy hls.js, signed-link recovery and explicit quality changes. One Web Audio source/analyser graph supplies live normalized bands; shader rendering and speech remain Phase 5.

Profiles isolate server query caches and browser event delivery buffers. Event batches seal before transmission and retry unchanged with user-scoped idempotency keys. Durable mood queues restore without autoplay; recent history provides resume actions. See [listener behavior](LISTENER.md), [state/audio decision](adr/0004-listener-state-and-audio.md) and [Phase 4 checks](artifacts/phase-4-report.md). All architecture material remains outside the product UI.
