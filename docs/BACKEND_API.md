# Waveform backend API

Public deployment adds `POST /auth/oidc/start` (S256 challenge, state, nonce) and `POST /auth/oidc/exchange` (authorization code, verifier, nonce). Its redirect is fixed to the configured frontend `/auth/callback`; the browser validates state before exchange. The local `/auth/login` email route returns 403 outside local mode. `DELETE /me/mood-data` removes only the authenticated user's mood sessions/state and redacts optional mood metadata on their playback events. Event `mood_context` accepts only numeric `valence`/`energy` in 0..1, never text. `/app/config` identifies local-demo versus OIDC mode. See [deployment and identity setup](deployment.md) for cloud origins and credentials. Local requests remain under the nginx `/api` prefix; the separate Render API uses root paths without that prefix.

Locally use `http://localhost:4173/api`; interactive schemas are at `/api/docs`. The listener integrates these routes. Private user-data routes require `Authorization: Bearer <access_token>`; health, configuration, sign-in and catalog/media capability routes have their documented public behavior.

## Local identity and preferences

`POST /auth/login` accepts `{"email":"calm@waveform.local"}` and returns `access_token`, token metadata and the user. Email-only sign-in is enabled only in the local environment: it demonstrates identity separation, not proof of email ownership. Tokens have a separate signing key and audience from media tokens. Replace this identity provider before deployment.

Two idempotently seeded profiles demonstrate different preferences: `calm@waveform.local` and `energy@waveform.local`. Each has saved tracks, listening history and an owned playlist. Restarting does not overwrite their edits.

| Method and route | Purpose |
| --- | --- |
| GET `/app/config` | Public capabilities and consent requirements; never returns keys |
| GET `/auth/demo-users` | Static local demo profiles; disabled outside local mode |
| GET `/me` | Current user and preferences |
| PUT `/me/preferences` | Audio quality (`auto`, `96`, `192`), AI sensitivity and valence/energy calibration |
| GET `/home` | Aggregated saved count, recent/resume tracks, playlists, recommendations and durable mood/queue |
| GET `/tracks/search?q=calm` | Authenticated title and local semantic search |
| GET `/library` | Saved tracks belonging to the current user |
| GET, PUT `/library/{track_id}` | Read or set `{"saved":true}`; repeated saves are idempotent |
| GET `/history?limit=50` | Current user's append-only playback history |

## Playlist management

| Method and route | Body or behavior |
| --- | --- |
| GET, POST `/playlists` | List owned playlists; create with `{"name":"Night listening","description":""}` |
| GET, PATCH, DELETE `/playlists/{id}` | Read, rename/update description, or delete an owned playlist |
| POST `/playlists/{id}/tracks` | Append `{"track_ids":["<uuid>"]}`; existing members are retained once |
| PUT `/playlists/{id}/tracks` | Reorder with the exact existing membership in the desired order |
| DELETE `/playlists/{id}/tracks/{track_id}` | Remove membership and compact positions |
| GET `/playlists/{id}/queue?shuffle=true` | Ordered or shuffled playback queue |

Foreign and missing playlists both return 404. Changes lock the owned playlist and update membership/order transactionally. Duplicate, missing or unknown entries in a reorder are rejected without changing it. Playlists contain at most 500 unique tracks. Deleting a playlist never deletes catalog media.

## Playback events

`POST /events` requires an `Idempotency-Key` header (1–100 letters, numbers, underscores or hyphens) and a batch of 1–100 events:

```json
{"events":[{"id":"<optional-client-uuid>","track_id":"<track-uuid>","event_type":"play","position_ms":1200}]}
```

Types are `play`, `skip`, `complete`, and `like`. Optional fields include bounded `completion_rate`, timezone-aware `occurred_at`, and bounded `mood_context`. Positions clamp to track duration; completed tracks resume from zero.

Replay the same key and unchanged payload safely. A changed payload for the same key returns 409. Explicit event IDs deduplicate across batches within the user; conflicting reuse also returns 409. Missing IDs are generated deterministically from user, key and batch position. A user row lock serializes concurrent batches. History commits before best-effort Redis updates, and new events invalidate personalized caches.

## Mood and recommendations

`POST /mood/parse` and `POST /aura/play` accept `{"text":"help me unwind","consent":true,"input_source":"typed"}`. Nonempty text requires explicit consent; text is capped at 500 characters. `/aura/play` also accepts empty text to use calibration. Voice input later supplies a transcript, never raw audio; optional STT timing is explicitly client-reported.

Local rules resolve common listening intentions; unfamiliar text uses local MiniLM embeddings against mood anchors. With an optional `GEMINI_API_KEY`, the adapter validates structured output, allows one retry within a shared 1.5-second deadline, and falls back locally with a bounded circuit after failures. No key is required. Live Gemini calls were not used for Phase 3 validation; its transport/schema behavior was tested with mocks.

Retrieval uses versioned 384-dimensional MiniLM vectors and pgvector cosine distance, selecting up to 200 candidates after hard tempo and recent-play exclusions. Personalized scoring is:

`0.45 × semantic + 0.25 × mood + 0.20 × affinity + 0.10 × novelty − skip_penalty`.

Mood similarity is `1 − EuclideanDistance(valence, energy)/sqrt(2)`. History and genre affinity decay with a 14-day half-life. Cold start explicitly uses `0.7 × mood + 0.3 × popularity`. Every returned recommendation includes contributions and an explanation. Empty eligible queues return an adjustment hint without bypassing filters.

Redis caches ranks/IDs for 60 seconds; fresh media URLs are signed when serializing. Keys include user revision, catalog update/version, query, exact mood and scoring settings. History/library/preferences changes invalidate the user's results. Redis outages use database-backed ranking, durable queue/history and bounded in-process rate limits. Queue-cache timestamps must match durable state, preventing stale recovery data from overwriting newer mood selections.

AI endpoints are limited to 30 requests per user/endpoint/minute by default and return 429 with `Retry-After`. Server traces report measured stages for internal debugging; the listener application has no request-trace page.

## Privacy and remaining release work

User data is scoped by authenticated identity. Mood text is stored only after consent; SQL error logging hides bound parameters. On each mood write, the user's transcripts older than 30 days are pruned. A scheduled retention sweep, production identity guidance, complete observability and final privacy checks belong to Phase 5. Email-only identity remains a local prototype feature.

Run `python scripts/check_phase3.py --resilience` to exercise real APIs and temporarily stop/restart only this project's Redis. Run `python scripts/check_phase3_ann.py` for the transaction-local HNSW availability check. Set `WAVEFORM_INTEGRATION_URL=http://127.0.0.1:4173/api` when running pytest to enable the concurrent real-service event test.
