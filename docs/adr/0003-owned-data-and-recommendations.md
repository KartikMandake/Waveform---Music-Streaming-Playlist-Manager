# ADR 0003: Owned music data and local personalized recommendations

Status: accepted, Phase 3.

## Decision

Keep user identity, saved tracks, ordered playlists, append-only events and mood sessions in the existing Postgres modular monolith. Local email-only JWT identity demonstrates separate profiles without paid setup. It is disabled outside local mode and must be replaced for a deployed service.

Playlist edits lock the owned row and replace ordered membership in one transaction. Every route filters by owner; foreign identifiers return 404. Batch events use user-scoped idempotency records and payload fingerprints, with explicit event IDs deduplicating across batches. User-row locking makes concurrent retries deterministic. Durable commits precede cache writes.

Use local MiniLM and filtered pgvector cosine retrieval followed by explainable configurable scoring. Keep mood parsing behind a provider port: local rules/embedding anchors work without keys; optional Gemini receives a bounded deadline, schema validation and a circuit fallback. A short Redis cache stores ranks and identifiers, while user revisions and catalog/model versions prevent stale personalization. Durable mood/queue timestamps guard cache recovery after outages.

## Consequences

This supplies one transactional source of truth and a keyless demonstration with isolated playlists and histories. Redis improves latency but does not own acknowledged events or selected queues. The twelve-track synthetic catalog validates behavior and index availability; it cannot establish large-catalog latency or recommendation quality. Phase 5 adds evaluation, scheduled retention, deployment guidance and final observability checks. Phase 4 exposes the implemented APIs in the listener interface.
