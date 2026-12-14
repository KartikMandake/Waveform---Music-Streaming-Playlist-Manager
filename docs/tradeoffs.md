# Release tradeoffs

React reuse preserves working components while the active listener owns its query cache and player state. Legacy screens remain in source for provenance but are outside the default App route. FastAPI is a modular monolith; Arq performs offline synthesis/encoding separately. This keeps request-path failures separate from media generation without introducing a distributed application for twelve tracks.

PostgreSQL stores ownership, event idempotency and vectors together. Redis improves queue/cache/rate-limit behavior but is not the source of durable listening history. Outages fall back to database ranking and bounded per-process limits; readiness still reports dependencies honestly. HLS requests validate track-scoped tokens for manifests and segments; this simple gateway trades API bandwidth for private storage and consistent local behavior.

The shader uses WebGL2 and audio band energy, with 1.5 second OKLab palette transitions. Pixel ratio and width are capped; hidden/offscreen rendering pauses. Reduced motion draws a static palette; failed WebGL uses CSS. Headless rendering performance is evidence for that test environment only.

Speech is a replaceable browser adapter with explicit consent and typed fallback. Automated tests simulate provider callbacks to verify the boundary, while real API and playback remain in use. They cannot verify a person's microphone, accent recognition or browser-vendor uptime.

Local mood rules and MiniLM anchors avoid required paid inference. Optional provider failures fall back under one deadline and a short circuit cooldown. Exact keyword priority is intentionally simple and may misread nuanced or mixed requests. Synthetic precision@3 results are a smoke evaluation over authored tracks and labels, not a user study.

Public deployment remains an environment-dependent release gate: actual identity-provider registration, private R2 configuration, real database/Redis connectivity, backups/restore, collector policy and representative load tests. Verified OIDC/PKCE exchange is implemented and tested with locally signed test tokens; a live provider login has not been claimed. Never expose local email login publicly. Render/R2 is the approved target; no cloud resources have been provisioned by this phase.
