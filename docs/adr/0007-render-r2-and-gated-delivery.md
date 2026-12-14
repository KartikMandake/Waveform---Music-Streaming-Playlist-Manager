# ADR 0007: Render static/API split, R2 and gated deployment

Status: approved implementation; live activation pending account configuration.

The user selected Render static frontend, Docker API, Postgres/vector and Key Value, with private Cloudflare R2. This supersedes earlier Neon and single-origin hosting preferences. Keep local Compose/MinIO working. Do not deploy the ingestion worker; run the same ONNX/FFmpeg code on the laptop through a bounded operator command.

The frontend needs an explicit public API origin and exact-origin CORS. Keep expiring API playlist capabilities and rewrite every segment to an expiring R2 GET URL, so bulk media avoids API egress. Set cross-origin anonymous audio before source attachment. Never assume a signed master protects its children. Keep R2 public access disabled.

Use verified authorization-code/S256-PKCE OIDC for public sign-in; demo email login remains local-only. Provider tokens require signature, issuer, audience, expiry, nonce, verified email and authorized-party checks. Matching email does not authorize linking identities. Short-lived test sessions can support smoke checks but require renewal; no permanent test login bypass is added.

Run advisory-locked Alembic at startup on the free API plan. A paid pre-deploy migration command is an optional, separately approved upgrade. Schema changes must remain compatible with the previous app version; app rollback does not downgrade the database automatically.

GitHub Actions validates pull requests and main pushes before triggering hooks pinned to the checked commit. Disable Render's own auto-deploy. Validate both hook configurations before side effects, preserve their secret query parameters, poll deployment status and verify both live versions. Never place credentials in Git, Docker build arguments or frontend environment variables.

The default free database expires after 30 days and has no managed backups. Paid compute/storage or identity features require explicit approval. The deployment guide lists cost options and live validation gates; prepared YAML is not evidence of a live release.
