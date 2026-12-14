# Deploy Waveform to Render

The approved deployment architecture is a Render static frontend and Docker API, Neon PostgreSQL/pgvector, Render Key Value and private AWS S3. Google OpenID Connect provides public sign-in. The worker runs only on your laptop. The Blueprint selects free Render resources and accepts an external Neon URL; it does not create a Render database. No paid resource is approved or automatically selected.

## Local use stays unchanged

Run `docker compose up --build`, then open http://localhost:4173. The local gateway supplies `/api`; MinIO, demo email profiles and the hosted local worker remain available. Do not load the legacy `backend/.env` into the new runtime.

## 1. Prepare accounts and identity

Use your GitHub repository, Render account, Neon project and existing AWS account. The Blueprint does not create Google OAuth credentials or an S3 bucket. Register a Google **Web application** OAuth client, or an equivalent RS256 OpenID Connect provider. Add the exact callback `https://YOUR-WEB.onrender.com/auth/callback` (and `http://localhost:4173/auth/callback` for local testing). Set up the consent screen and test users if the client is in testing mode. Request only `openid email`; no paid AI service is required.

The browser uses a random state, nonce and S256 PKCE verifier in sessionStorage. The API exchanges the one-use code and validates signature, issuer, audience, expiry, nonce, authorized party and verified email. User IDs derive from issuer/subject; matching emails are never silently linked across providers or to local demo identities. Provider email collisions return a conflict for operator review. Local email-only login remains forbidden in public mode.

[Google OIDC setup](https://developers.google.com/identity/openid-connect/openid-connect).

For assisted provisioning, `.env.deploy` (gitignored) stores `RENDER_API_KEY`, `WAVEFORM_DATABASE_URL` (Neon direct), `WAVEFORM_OIDC_CLIENT_ID` and `WAVEFORM_OIDC_CLIENT_SECRET`, plus AWS S3 configuration (`AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`). This is an operator input file, not a frontend/build environment. Keep credentials out of chat and Git.

## 2. Configure private AWS S3 storage

The user declined R2 because enrollment requires payment details, and chose their existing AWS account for S3 instead of Backblaze B2. Create (or designate) a **private** S3 bucket with **Block all public access** enabled, preferably in a region near Render Frankfurt (such as `eu-central-1`) or matching your existing bucket region. Keep all objects private; never enable public bucket policies or ACLs.

Create scoped IAM credentials (or separate read-only serving and read/write ingest IAM users) restricted to the Waveform bucket (`arn:aws:s3:::YOUR-BUCKET` and `arn:aws:s3:::YOUR-BUCKET/*`):
- Serving API key: `s3:ListBucket` (optional for readiness `HeadBucket`) and `s3:GetObject`.
- Laptop ingest key: `s3:ListBucket`, `s3:GetObject`, `s3:PutObject`, and `s3:HeadObject` (plus `s3:DeleteObject` only if pruning).

Set an AWS Budgets zero-spend / low-threshold alert on your AWS account so unexpected traffic does not surprise you. Never place IAM keys in frontend configuration or Git.

Set the bucket's S3 CORS policy with a credential allowed to configure that bucket, replacing the origin with the exact frontend origin, without a trailing slash:

```json
{
  "CORSRules": [{
    "AllowedOrigins": ["https://YOUR-WEB.onrender.com"],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": ["Range"],
    "ExposeHeaders": ["Accept-Ranges", "Content-Length", "Content-Range", "ETag"],
    "MaxAgeSeconds": 3600
  }]
}
```

The API signs master and variant playlist capabilities and rewrites each segment to a separate short-lived AWS S3 presigned GET URL. Artwork also uses presigned GETs. The bucket remains private; signed URLs are bearer capabilities and must not enter logs, issue bodies or screenshots. The frontend audio element uses `crossOrigin="anonymous"` so decoded native-HLS audio can reach the Web Audio analyser. Expired media triggers fresh stream acquisition. Leave `WAVEFORM_S3_ENDPOINT_URL` empty so `boto3` signs standard virtual-hosted HTTPS URLs (`https://YOUR-BUCKET.s3.YOUR-REGION.amazonaws.com/...`) without redirects. Configure CORS via the AWS Console (Permissions -> Cross-origin resource sharing) using the `CORSRules` array (`[ { "AllowedOrigins": ... } ]`) or via boto3 `put_bucket_cors(Bucket=..., CORSConfiguration=...)`.

## 3. Configure Neon and the Render Blueprint

Create or select a **Free** Neon project near Render Frankfurt, using PostgreSQL 16 or newer (the supplied project runs PostgreSQL 18). In Neon Connect, turn **Connection pooling off** and copy the direct URL into ignored `.env.deploy` as `WAVEFORM_DATABASE_URL`; use the same URL in Render and `.env.cloud`. The hostname must not contain `-pooler`. Startup migrations and ingestion use session advisory locks, which transaction pooling cannot preserve. The API uses a small application-side pool (three connections plus two overflow).

The database owner must be allowed to create `vector`; the initial Alembic migration enables it. Neon supports [pgvector](https://neon.com/docs/extensions/pgvector). Use a separate empty database for first deployment; never point migrations at unrelated application data. No automatic import from local PostgreSQL or MongoDB is performed.

The default Neon URL includes `sslmode=require&channel_binding=require`. Our asyncpg adapter converts this to an explicit verified-TLS context using operating-system CA roots, checking the certificate and hostname, because asyncpg does not accept libpq's channel-binding option. This is Neon's documented alternative; local Compose URLs remain unchanged. [TLS guidance](https://neon.com/docs/connect/connect-securely), [direct connections and locks](https://neon.com/docs/connect/connection-pooling).


Create a Blueprint from `render.yaml` after the code is committed to the repository. Review the resource selections before applying: API `free`, Key Value `free`, static site; Neon is configured separately. No cloud worker is defined. Render resources use Frankfurt; choose a nearby Neon region to reduce latency.

Render assigns unique service hostnames; use the actual assigned origins, not the display names. Fill the Blueprint's `sync: false` variables. If origins are not available until the first creation, set the final values and redeploy before expecting usable sign-in/media. Public configuration validates HTTPS origins, identity settings and exact CORS; syntactically valid placeholder domains still need replacement, which live smoke checks must verify.

API settings:

| Variable | Value |
| --- | --- |
| `WAVEFORM_ENVIRONMENT` | `production` |
| `WAVEFORM_DATABASE_URL` | Neon direct connection URL with verified TLS |
| `WAVEFORM_REDIS_URL` | Blueprint's internal Key Value URL |
| `WAVEFORM_API_PUBLIC_URL` | `https://YOUR-API.onrender.com` |
| `WAVEFORM_API_ROOT_PATH` | Empty string; API routes are rooted at `/` on Render |
| `WAVEFORM_FRONTEND_ORIGIN`, `WAVEFORM_PUBLIC_ORIGIN` | Exact `https://YOUR-WEB.onrender.com` |
| `WAVEFORM_CORS_ORIGINS` | JSON array containing only that frontend origin |
| `WAVEFORM_S3_ENDPOINT_URL`, `WAVEFORM_S3_REGION`, `WAVEFORM_S3_BUCKET` | Empty string (standard AWS S3), matching AWS region, private S3 bucket name |
| `WAVEFORM_S3_ACCESS_KEY`, `WAVEFORM_S3_SECRET_KEY` | Bucket-scoped AWS IAM access key ID and secret access key |
| `WAVEFORM_JWT_SIGNING_KEY`, `WAVEFORM_MEDIA_SIGNING_KEY` | Independent random values; Blueprint generates them |
| `WAVEFORM_OIDC_ISSUER` | `https://accounts.google.com`, or your exact configured issuer |
| `WAVEFORM_OIDC_CLIENT_ID`, `WAVEFORM_OIDC_CLIENT_SECRET` | Registered OAuth client credentials |
| `WAVEFORM_MEDIA_DELIVERY` | `presigned` |
| `WAVEFORM_AUTO_SEED`, `WAVEFORM_WORKER_REQUIRED`, `WAVEFORM_REDIS_REQUIRED` | `false` |
| `WAVEFORM_INFERENCE_CONCURRENCY` | `1` default; preserves 512 MB memory headroom |

Set frontend `VITE_API_BASE_URL=https://YOUR-API.onrender.com` at build time. This is public configuration; never prefix secrets with `VITE_`. SPA `/* → /index.html` handles refreshes of Search, Library, playlist and auth callback routes. It does not introduce an architecture page.

The API listens on Render's `$PORT`, and `/healthz` is the platform liveness check. `/readyz` checks PostgreSQL/vector and private storage; optional Redis/worker status is reported explicitly. Cache loss does not erase database-owned history, saves, playlists or queues. Authentication and AI rate limits stay enabled, with a bounded per-process fallback during Redis failure. External access to Render Key Value starts disabled; Neon uses its authenticated TLS endpoint. Neon IP allowlisting is plan-dependent and is not a prerequisite for this Free setup.

## 4. Migrations and first ingestion

The free-tier default runs Alembic in `python -m waveform.bootstrap` before binding the HTTP port. The migration environment obtains a session-scoped PostgreSQL advisory lock, waits at most 60 seconds for competing deploys, and fails the deploy if migration fails. Do not run migrations during Docker builds. The existing initial migration enables `vector`; validate the provider extension supports the configured HNSW features.

If a paid API is explicitly approved later, set its pre-deploy command to `python -m alembic -c /app/apps/api/alembic.ini upgrade head`. The locked startup check is then a no-op when already current. Pre-deploy commands are not available on free web instances. Use additive, backwards-compatible schema changes while the previous API version can still serve traffic. [Render deployment lifecycle](https://render.com/docs/deploys), [Neon vector support](https://neon.com/docs/extensions/pgvector).

For ingestion, add **only your laptop's current public IP /32** to the Render Key Value external connection allowlist. Put its external `rediss://` URL and the Neon direct TLS URL in ignored `.env.cloud`, along with the same cloud application settings from `.env.example` and the ingest read/write AWS S3 credential. Neon Free does not require purchasing IP allowlisting; if you already use a tier with allowlisting, include the laptop and Render service outbound ranges. Never open Render Key Value to all IPs for convenience.

The single ingest/seed command builds or reuses the laptop image and runs the bounded operator task:

```powershell
docker compose --env-file .env.cloud -f infra/ingest.compose.yaml run --build --rm ingest
```

This runs the local Arq consumer, verifies/repairs all generated objects and vectors, waits for twelve ready tracks, then exits. Retries use database state and per-track advisory locks. Rerunning after volatile queue loss reconstructs jobs without deleting tracks or changing their IDs. It does not migrate or prune cloud data. Run the deployment migration first. Remove laptop ingress allowlist entries when operator work is finished. No hosted worker is required for serving existing tracks.

## 5. GitHub Actions deployment gates

Both Render services have native auto-deploy **Off** (`autoDeployTrigger: off`). Keep it Off in the dashboard as well. Workflow `.github/workflows/deploy.yml` validates PRs and pushes to main: frontend lint/audit/build, palette checks, Python tests, Docker image build, real Compose integration/media/resilience tests and desktop/mobile browser checks. Only a successful push-to-main validation triggers deployment. Pull requests receive no deployment secrets.

In GitHub's `production` environment, add:

| Kind | Name | Purpose |
| --- | --- | --- |
| Secret | `RENDER_API_DEPLOY_HOOK` | API service's secret deploy hook |
| Secret | `RENDER_WEB_DEPLOY_HOOK` | Static service's secret deploy hook |
| Secret | `RENDER_API_KEY` | Poll deployment status and verify commit |
| Variable | `RENDER_API_SERVICE_ID`, `RENDER_WEB_SERVICE_ID` | Actual `srv-...` IDs |
| Variable | `WAVEFORM_API_URL`, `WAVEFORM_WEB_URL` | Actual HTTPS origins |
| Secret | `WAVEFORM_SMOKE_TOKEN` | Short-lived app session from a dedicated verified test identity |

The deployment script sends the exact checked Git SHA to each hook, waits for `live`, rejects mismatched commits and fails on any deploy failure. It deploys API first, then frontend. Concurrency serializes deployment workflows. Hook success alone is not treated as deployment success. No automatic data rollback is performed.

The smoke token uses the normal configured app-session lifetime (24 hours by default); renew it from a real test-user sign-in before a release. There is no never-expiring bypass identity. Automated smoke verifies that authenticated session with `/me`, then `/aura/play` and all media levels. Full interactive OAuth login still needs a browser/user when the provider requires MFA or consent. Protect the production environment and repository workflows; never expose secrets to fork PRs. [Deploy hooks](https://render.com/docs/deploy-hooks).

## 6. Release and live smoke checks

Set `WAVEFORM_SMOKE_API_URL`, `WAVEFORM_SMOKE_WEB_URL` and `WAVEFORM_SMOKE_TOKEN` privately. Run:

```powershell
python scripts/smoke_live.py --browser
```

Install Python Playwright and Chrome first if using `--browser`. The script checks liveness, readiness, a verified login session, mood queue, both HLS variants and every segment, strict CORS, tampered token rejection and SPA refreshes. Browser mode verifies decoded playback and nonzero analyser data. It prints booleans/counts, never tokens or signed URLs. For the local demo only, use `python scripts/smoke_live.py --demo --browser`. A passing local run is not evidence of a successful cloud deployment.

Run `python scripts/check_api_memory.py` with the local stack ready to measure the actual API image in a disposable 512 MiB container. It exercises cold/warm maximum-length mood input with four concurrent clients and records cgroup peak/OOM data in `docs/artifacts/phase-5-memory-check.json`. ONNX weights and embedding version are unchanged unless a representation migration is explicitly planned.

Before a demo: check Neon compute/storage/transfer allowances; verify S3 objects/CORS and AWS usage/budget alerts; confirm OAuth redirect/test-user registration; renew the test session; warm the free API; verify twelve ready tracks; run live smoke/browser playback; check rate-limit behavior and recent error logs; save deployment IDs and tested SHA. Test denied/unsupported speech and OS reduced motion separately.

## Rollback and recovery

Redeploy the last known-good API commit, then its compatible frontend commit, using the dashboard or exact-commit hooks. Verify `/healthz`, `/readyz`, login and playback again. Do not downgrade the database automatically: rolling back app code does not restore database state. Avoid destructive migrations; take a logical backup before schema/data changes and validate restoration into a separate database before relying on it. Neon Free has limited restore history; keep a logical export and validate restoration separately before relying on recovery. Use a direct connection for pg_dump/pg_restore. Never remove volumes, buckets or database rows as part of routine deployment.

After Redis is emptied, serving falls back to authoritative PostgreSQL. Rerun the laptop ingestion command if broker jobs were lost; object checks and deterministic IDs prevent duplicate catalog records. If S3 objects are missing, the same operator command repairs them. An intentionally stopped laptop worker does not make the serving API unhealthy.

## Costs and known limits

As checked 2026-12-14: Neon Free includes 1 GB storage, 100 CU-hours and 5 GB public transfer per project monthly, and suspends compute after five idle minutes; free API sleeps after 15 idle minutes and shares 750 instance-hours/month. Free Key Value is volatile (25 MB/50 connections). Hobby includes 5 GB outbound and 500 pipeline minutes; overage is billed. AWS S3 usage depends on your existing AWS account plan: if outside the AWS Free Tier / 6-month Free plan, S3 Standard storage is billed per GB-month (~$0.023/GB-month in `us-east-1`) plus request charges and ~$0.09/GB internet egress (the 12-track catalog is ~10.9 MB total). Keep an AWS Budgets alert configured, and verify IAM bucket scoping before publishing. See [the audited cost table](deployment-plan.md) and current [Render](https://render.com/pricing), [free-tier](https://render.com/docs/free) and [AWS S3](https://aws.amazon.com/s3/pricing/) documentation before provisioning.

Neon Free costs $0 within its allowances. Optional Neon Launch is usage-based at $0.106/CU-hour plus $0.35/GB-month storage; it has no fixed monthly total. A continuously active 0.25 CU compute for 730 hours with 1 GB storage is about $19.70/month before transfer, restore-history or other charges. [Neon plans](https://neon.com/docs/introduction/plans). A paid 512 MB API adds $7/month; paid 256 MB Key Value adds $10/month. All paid changes require separate approval. Identity-provider paid features, domains and AI-provider keys are optional and unprovisioned. Browser speech may use a vendor service and is not guaranteed offline. Twelve synthetic tracks and local memory checks do not establish production capacity. Render's free API CPU can make cold inference slower than local Docker. No cloud deployment is complete until its actual origins, accounts, secrets and live smoke results are recorded.
