# Phase 5 release candidate and deployment handoff

Date: 2026-12-14. Local listener features are implemented and tested. Cloud deployment configuration is prepared; no Render/R2 resources have been created and no live cloud deployment is claimed. Account credentials and identity registration are outstanding.

## Delivered behavior

The WebGL2 aurora responds to the shared audio analyser and interpolates mood palettes in OKLab over 1.5 seconds. It pauses when hidden/offscreen and supports static reduced motion, context loss/recovery and CSS fallback. Voice input requires browser-provider disclosure and opt-in; transcripts require separate mood-personalization consent before playback. Typed input remains available. Settings exposes owner-scoped mood deletion, and scheduled retention clears old text/results and saved mood state.

Deployment uses a static React frontend, Docker API, Postgres/vector, volatile-tolerant Key Value and private R2. Public sign-in verifies OIDC code/PKCE tokens; local email profiles stay local-only. R2 media mode signs each segment separately while keeping rewritten playlists behind scoped expiring capabilities. Laptop ingestion consumes its cloud queue locally, verifies/repairs catalog objects and exits. Alembic acquires a bounded deployment lock before startup.

Render native auto-deploy is disabled in the Blueprint. GitHub Actions checks lint, dependency audits, build, Python tests, Docker build, real services and browser behavior before a main-branch deployment. Both hooks receive the checked SHA; hook query secrets are preserved; live status/commit identity is verified before smoke checks. The default selects only temporary free tiers. Paid provisioning and destructive data operations remain unapproved.

## Validation evidence

| Check | Observed result |
| --- | --- |
| Frontend TypeScript/production build | Passed after React Router/Vite security updates |
| ESLint | Passed; two inherited Fast Refresh warnings in preserved legacy components |
| npm audit | Zero known vulnerabilities; `phase-5-npm-audit.json` |
| API tests on upgraded runtime | 63 passed including the real-service integration test; JUnit evidence in `phase-5-api-tests.xml` |
| API integration/ownership/media/resilience | Final scripted regression passed playlist ownership, event deduplication, private media scope/expiry, real vectors and Redis outage/recovery |
| Desktop/mobile journeys | Passed at 1440px and 390px: playlists, saves/search, mood, quality, seek, offline batching and profile switch; no page errors/overflow |
| Player recovery | Passed resume, explicit renditions, expired-manifest recovery, previous/next, automatic completion and expired-session handling |
| Visualizer/speech/privacy browser checks | Passed animated, reduced and fallback modes; actual frame rates recorded per test environment; no page errors |
| OIDC browser boundary | Simulated provider verified S256 challenge/nonce/state and one exchange under StrictMode; wrong state made no exchange |
| OIDC API verification | Locally RSA-signed test tokens accepted; wrong signature/issuer/audience/expiry/nonce/authorized party and unverified emails rejected |
| Database privacy | Owner-scoped deletion, isolation, expired sessions/state cleanup, playback mood-metadata redaction without playback deletion, and stale Redis non-restoration passed |
| Cache emptied | Disposable Redis restarted at zero keys; durable queue/library survived; operator reconstructed and verified all 12 tracks; existing Redis was not flushed |
| Memory cap | Final image: 512 MiB cap, 500-character input, four concurrent clients, nine requests; observed 172.56 MiB peak, zero OOM kills |
| Fresh offline startup | Fresh temporary database/private bucket, API/worker/datastores on an internal network, no remote AI key; all 12 originals ingested and decoded browser/analyser playback passed; no persistent test volumes created |
| Cross-origin presigned media | Separate frontend/API origins with isolated private MinIO standing in for R2; real signed segments/artwork, exact-origin CORS, seek and nonzero analyser passed; no page errors |
| Palette math | OKLab reference midpoint, endpoints, category boundaries and finite/gamut bounds passed |
| Synthetic relevance | Mean precision@3 = 0.7778 across nine fixed authored queries; raw labels/results saved; not an independent listener study |
| Render/GitHub configuration | Published schema validation passed for both YAML files; no hosted worker/paid plan; auto-deploy off |
| Local smoke | Real session, health/readiness, mood, both variants and 14 segments, tamper rejection, strict CORS, route refresh and decoded browser/analyser playback passed |

The exact installed Linux image audit reports zero known advisories across 70 runtime packages (`phase-5-python-audit.json`). PyJWT, FastAPI/Starlette, React Router and frontend tooling were upgraded to address the audit findings. The final rebuilt-container regression completed successfully. Remaining warnings are the inherited frontend Fast Refresh notices, the lazy HLS chunk-size notice, and upstream FastAPI/TestClient deprecation notices; none failed a check.

Audio activation is primed synchronously from user-initiated track, playlist and mood playback before asynchronous loading. This follows browser autoplay policy for the Web Audio context. Regression checks require a running single context and actual nonzero analyser samples, with a bounded readiness wait instead of a fixed sampling delay.

Screenshots: `phase-5-animated.png`, `phase-5-reduced.png`, `phase-5-fallback.png`. Browser speech and identity-provider callbacks are simulated in automated boundary tests; actual API/media remain real. A person's microphone, live Google consent/MFA and cloud R2 delivery have not been represented as tested without credentials.

## Remaining environment gates

GitHub CI run 49301504474 passed all validation gates, including browser audio and clean offline startup. The browser account connection is unavailable. Render API access has been verified read-only; the existing unrelated service is untouched. Neon direct verified-TLS access is confirmed (PostgreSQL 18, pgvector 0.8.7 available); its initially empty database was migrated to Alembic head successfully. Cloudflare token access is confirmed, with a separate seven-day R2 management token stored only in the ignored operator file. R2 reports that dashboard activation is required; no billing activation or bucket creation has occurred. Google client credentials remain pending. The latest target uses Neon instead of Render Postgres. Provider TLS handling uses system CA roots explicitly; the newer adapter regression suite brings the API total to 65 tests. GitHub CLI authentication is available. Register the public OAuth client, configure private R2 and exact-origin CORS, supply service credentials through secure settings, enable the GitHub production environment, and run live smoke against actual assigned origins. Use a short-lived session from a dedicated real test identity; no login bypass is included.

See [deployment setup/rollback](../deployment.md), [approved audit/costs](../deployment-plan.md), [privacy](../privacy.md) and [demo walkthrough](../demo-script.md). No extra development phase is proposed; cloud activation is a remaining release gate within Phase 5.

Latest update: R2 enrollment was declined because it required payment details, and the user chose their existing AWS account for private AWS S3 storage alongside Render static/API/Key Value, Neon Postgres, and Google OIDC. The existing private MinIO presigning/browser evidence verifies the S3v4 protocol seam; live AWS S3 acceptance requires verifying/creating the dedicated private bucket, exact-origin CORS, and IAM credentials. Neon migrations are already applied; do not reset that database.
