# Render deployment audit and approval plan

Audit date: 2026-12-14. Status: implementation approved by the user's “proceed”; temporary free configuration selected pending any explicit paid-tier approval. Deployment code is being validated; no cloud resources created, no deployment triggered, no cloud data deleted. The audit table below describes the pre-implementation findings. Product name remains Waveform. The supplied reference calls it Aura, while `/aura/play` remains the existing API contract. The shared ChatGPT URL returned no readable content; this plan uses the pasted requirements.

Latest user decision: use Neon Postgres, Google OIDC, and private AWS S3 on the user's existing AWS account. R2 enrollment was declined because it required payment details, and Backblaze B2 was superseded when the user confirmed they already have an AWS account and prefer AWS S3. This overrides the original Render Postgres/R2 choices. The current topology is a Render static frontend, separate Render API, Neon Postgres, Render Key Value and private AWS S3. Local Compose with MinIO remains supported. No Kubernetes, Jenkins, hosted ingestion worker, or listener architecture/concept pages are planned. SPA rewrites cover existing routes without introducing an architecture page.

## What will not work unchanged

| Area and evidence | Required change |
| --- | --- |
| `compose.yaml`, `infra/docker-compose.yml`: local service DNS, loopback gateway, named volumes and Linux container dependencies | Render deploys individual services, not this Compose topology. Define cloud resources independently; retain Compose for local use. |
| `apps/web/src/listener/api.ts`: hardcoded `/api`; `catalog/media.py`, `catalog/serialize.py`: relative `/api/media` URLs | Separate frontend/API origins require an explicit Vite API origin and absolute media/artwork URLs. Align public API routes, docs root path and local gateway routing. |
| `PlayerBar.tsx`: audio element has no `crossOrigin` | Set anonymous cross-origin media loading before attaching sources. Allow only the real frontend origin on API and R2; verify analyser receives nonzero data in native and hls.js paths. |
| Media gateway reads private S3 objects and rewrites child URIs with track JWTs | R2 adapter is mostly reusable, but signing the master alone cannot secure HLS children. Keep signed API playlists, rewrite every variant/segment URL, and deliver bulk segments/artwork via short-lived R2 presigned GETs to avoid Render audio egress. |
| `auth/router.py`: public mode disables email-only login; OIDC fields have no working sign-in implementation | Implement and validate real public authentication before publishing. Preserve local demo profiles only for local mode. Provider issuer/client registration is required; credentials must stay outside Git. |
| Startup automatically seeds in local Compose; readiness expects worker heartbeat | Disable auto-seed and worker-required checks in cloud mode. Keep database/storage checks and cache fallback visible. Run ingestion only from the laptop. |
| Seed enqueues Arq jobs but does not run an Arq worker | Supply one laptop Docker command that starts a bounded local consumer, enqueues/repairs jobs, waits for verified catalog readiness, and exits. Cloud queue alone cannot perform ingestion. |
| Redis fallback already preserves durable history and queues | Test an actually empty disposable queue/cache instance, not only downtime. Reconcile abandoned ingestion state from Postgres and requeue idempotently without duplicating tracks. Never flush an existing datastore without approval. |
| `bootstrap.py` runs Alembic at each process startup without a migration lock | Add a dedicated migration command with a Postgres advisory lock and fail-fast behavior. Paid API: pre-deploy command. Free API: locked startup migration; no unsupported pre-deploy/one-off job assumptions. Use additive migrations and compatible rollbacks. |
| Database URLs and storage defaults are local | Use Render private DB/Key Value URLs inside Render; external TLS URLs and a laptop IP allowlist for operator ingestion. Validate pgvector version supports the current iterative HNSW settings. Set R2 endpoint, region `auto`, bucket and scoped keys. |
| No root GitHub deployment workflow or Render blueprint | Add PR/main checks, exact-commit deploy triggers, both service hooks, concurrency control and deploy-status polling. Disable Render auto-deploy on both services. |
| Dependency audit found stale packages | Compatible updates have been applied locally. Remaining major-version/security findings need resolution or explicit reachability assessment and regression tests before the deployment gate. |

## Memory findings

The API and laptop worker already share quantized ONNX MiniLM, with version `minilm-1110a243-quint8-avx2-mean-v1`, 384 dimensions, pinned model revision and checksum-verified ~23 MB ONNX weights. No PyTorch model conversion or re-embedding is currently justified.

After the real API/browser checks, `docker stats` reported 161.6 MiB API working usage. A subsequent cgroup read reported 171,642,880 current bytes (~163.7 MiB) and 261,029,888 peak bytes (~248.9 MiB). The container had no 512 MB memory cap, so these are preliminary local measurements, not proof of the Render limit. After approval, test cold/warm inference, maximum-length input and concurrent requests in a disposable container capped at 512 MB; record cgroup peak and OOM events. Bound inference concurrency and cache connections as necessary. Change embedding version/re-embed only if the representation changes, with approval before any destructive migration.

## Current provider constraints and costs

USD per month before tax, checked against current official documentation. Usage charges and account-specific allowances must be checked again when provisioning.

| Component | Free choice | Paid choice relevant to this app |
| --- | --- | --- |
| Render workspace/static frontend | Hobby/static hosting has no base fee | Pro workspace is unnecessary for this plan. |
| Render API | Free 512 MB; sleeps after 15 idle minutes, shared 750 instance-hours/month | 512 MB compute: $7/month. |
| Render Postgres (unselected alternative) | 1 GB, expires after 30 days; no backups | Smallest paid compute: $6/month plus $0.30/GB-month storage; 1 GB gives $6.30/month. |
| Neon Postgres (selected) | 1 GB, 100 CU-hours and 5 GB public transfer per project/month | Optional Launch: $0.106/CU-hour plus $0.35/GB-month; usage-based, no fixed monthly total. |
| Render Key Value | 25 MB, 50 connections, loses state on restart | 256 MB persistent instance: $10/month, optional. |
| R2 Standard (declined; billing enrollment required) | 10 GB-month, 1M Class A, 10M Class B operations included monthly; no egress fee | Overage: Class A $4.50/million, Class B $0.36/million. Storage transition described below. |
| AWS S3 (selected; existing account) | Within AWS Free Tier / Free plan credits if eligible (5 GB Standard storage, 20k GET / 2k PUT first 12 months on legacy Free Tier, or up to 6 months on new Free plan) | Outside Free Tier: ~$0.023/GB-month Standard storage + ~$0.09/GB internet egress + request fees; ~10.9 MB demo catalog costs pennies for small demos. |
| GitHub Actions | Depends on repository visibility/account allowance | No paid runner or add-on is planned; verify included private-repo usage before enabling. |
| Auth provider/domain | Use an existing supported identity provider and provider subdomains | Paid identity plans/custom domain purchases are excluded pending a provider decision. |

Render Hobby includes 5 GB outbound bandwidth/month, then $0.15/GB, and 500 pipeline minutes, then $5/1,000 minutes. Direct R2 segment delivery avoids routing audio through Render, but API/frontend traffic still counts. [Render pricing](https://render.com/pricing), [bandwidth](https://render.com/docs/outbound-bandwidth), [pipeline](https://render.com/docs/build-pipeline).

R2 documents a Standard storage increase: subscriptions begun before 2027-01-01 retain $0.015/GB-month until 2027-03-15; new subscriptions from 2027-01-01 use $0.0185/GB-month immediately. Existing pay-as-you-go subscriptions switch on 2027-03-15. Free allowances remain material for this small catalog. Use Standard storage, not Infrequent Access. [R2 pricing](https://developers.cloudflare.com/r2/pricing/).

Selected setup: Neon Free, free Render API/Key Value/static hosting, and private AWS S3 on your existing AWS account. Optional paid 512 MB Render API adds $7/month; paid Key Value adds $10/month. Optional Neon Launch at 0.25 CU continuously for 730 hours plus 1 GB storage is about $19.70/month, before transfer, restore history and other usage. No paid Render/Neon option is authorized. Neon Free suspends after five idle minutes and is constrained by monthly compute allowances; continuous activity can exhaust them. [Neon plans](https://neon.com/docs/introduction/plans), [Render free limits](https://render.com/docs/free).

AWS S3 works directly with `boto3` presigned GET URLs (`s3v4`) and exact-origin CORS. If the existing AWS account is past its Free Tier window, standard S3 storage/egress rates apply, so configure an AWS Budgets alert and restrict IAM permissions to the dedicated Waveform bucket. [AWS S3 pricing](https://aws.amazon.com/s3/pricing/), [AWS Free Tier](https://aws.amazon.com/free/free-tier-faqs/).

## Implementation sequence after approval

1. Resolve remaining dependency findings and finish the current regression gate. Preserve all existing uncommitted development and private environment files.
2. Add the static-site API-origin setting, absolute media URLs, route refresh rewrite, strict CORS and cross-origin audio support. Preserve local `/api` proxy defaults.
3. Implement verified cloud sign-in, ownership checks and the matching browser flow. A live smoke login must use a dedicated test identity/approved flow, never a public backdoor or email-only cloud mode.
4. Add S3-compatible delivery (AWS S3): private bucket with Block Public Access, API-scoped signed playlists and independently expiring segment/artwork presigned URLs. Configure exact frontend-origin GET/HEAD CORS, Range request header and exposed range/length headers. Test missing/tampered/expired capabilities and full HLS decode. Leave `WAVEFORM_S3_ENDPOINT_URL` empty for native AWS S3 virtual-hosted presigned URLs.
5. Add locked migrations, TLS URL normalization, explicit no-worker serving settings and durable recovery from cache/queue loss. Verify Neon's installed vector extension. [Extensions](https://neon.com/docs/extensions/pgvector), [Key Value networking](https://render.com/docs/key-value), [paid pre-deploy support](https://render.com/docs/deploys).
6. Add the laptop operator wrapper. Intended single command: `docker compose --env-file .env.cloud -f infra/ingest.compose.yaml run --rm ingest`. It will use external TLS database/queue endpoints and AWS S3 credentials from an ignored file, run a local ingestion consumer, verify objects/vectors, and stop. It will not deploy a worker to Render.
7. Measure the 512 MB container under load. Record actual model warm-up, peak memory and failures. Retain ONNX/version if it fits; do not silently change vectors.
8. Deliver `render.yaml`, `.github/workflows/deploy.yml`, `.env.example` additions, `docs/deployment.md` and a live smoke-test script. PR and main jobs lint, test and build the API image; main deploys only after success, pinned to the checked commit. Disable native auto-deploy, poll both deployments and verify deployed version. Keep hook URLs secret. [Deploy hooks](https://render.com/docs/deploy-hooks).
9. Validate locally with Compose/MinIO and disposable infrastructure, then provision only the approved service tiers after account access is available. Create/configure the private AWS S3 bucket and identity registration; add secrets in service/account settings. Never print them in logs or artifacts.
10. Run live smoke checks: `/healthz`, readiness, login, `/aura/play`, ownership, signed master/variant/segment GETs, tamper/expiry rejection, browser playback/seek, nonzero analyser output, route refresh, exact CORS and request limits. Record screenshots and deployment IDs. Document backup/restore, rollback order and pre-demo warm-up. Avoid automatic database downgrades.

## Configuration inventory

Frontend public build configuration: `VITE_API_BASE_URL`, plus public identity-client configuration if needed. Never put database, R2 or signing secrets in a `VITE_` variable.

API private configuration: environment, Neon direct verified-TLS database URL, Redis URL, AWS S3 region/bucket/access key/secret (and empty `WAVEFORM_S3_ENDPOINT_URL`), independent JWT and media signing keys, API/public/frontend origins, exact CORS allowlist, identity-provider issuer/client ID/secret as required, `AUTO_SEED=false`, `WORKER_REQUIRED=false`, explicit Redis fallback policy, model directory and optional OTLP/Gemini configuration. Keep inference local by default.

GitHub: secret API and frontend deploy hooks; Render API key/service IDs only if needed for deployment polling; dedicated smoke-test credentials/session configuration for the approved identity provider. Store public frontend/API origins as variables. Laptop: a separate ignored `.env.cloud` with external database and TLS Key Value URLs plus ingest-scoped AWS S3 credentials. Restrict Render Key Value external ingress to the laptop's public IP. Neon Free uses authenticated verified TLS; its optional IP Allow feature requires Scale and is not provisioned.

## Approval record and remaining access

The user approved implementation by replying “proceed”. The temporary free demo configuration is prepared because no paid tier was selected. No paid provisioning is approved. Actual public identity registration and Render/Cloudflare access remain required before live activation; GitHub CLI access is available. Paid options remain decisions for the user if they choose a continuing deployment. No secrets should be pasted into this document or committed.
