# 0002: Modular monolith with a separate offline worker

Status: accepted in the approved implementation plan.

## Context

Mood analysis, catalog embeddings and audio processing fit the Python ecosystem. Long-running ingestion should not block interactive recommendation requests. A prototype must be understandable and operable on one developer machine.

## Decision

Use one Python 3.12 FastAPI application with explicit auth, catalog, library, history, recommend and mood boundaries. Use a separate Redis/Arq process for offline ingestion. Share infrastructure adapters through `core`, not via internal HTTP microservices. Postgres/pgvector is the durable source of truth; Redis is an expiring operational store.

## Alternatives

- Microservices add network failure modes and deployment overhead without a demonstrated independent scaling need.
- An Express request tier with a separate ML request service introduces an unnecessary language boundary for the new pipeline.
- Running FFmpeg/embedding ingestion directly in a request handler would couple interactive latency to heavy work.

## Consequences

The existing Express/MongoDB/Clerk backend remains as legacy code, excluded from Compose and Docker context. No existing Atlas data is migrated. Worker health is separate from API liveness. Module extraction later requires measured scaling needs, explicit contracts and durable event/data ownership; the initial boundaries make that transition possible without pretending it is required now.
