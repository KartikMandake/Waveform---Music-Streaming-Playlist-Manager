# Generated catalog and media ingestion

## Run and observe

`docker compose up` migrates the catalog and queues the twelve recipes automatically. The separate Arq worker synthesizes them, measures audio features, encodes HLS, generates artwork, embeds descriptions, uploads private objects, verifies them and then publishes each track. Poll `GET /api/catalog/status` for real stage/attempt state. No WebSocket, paid key or external recording dataset is needed.

`make seed` and `docker compose exec api python -m waveform.seed --wait` expose the same idempotent path. `--repair --wait` checks existing objects and regenerates missing/damaged generated assets. It does not clear the catalog or replace identities/creation dates. A broker failure leaves durable queued rows for a later seed retry rather than pretending ingestion succeeded.

## Original compositions and features

The catalog contains twelve 24-second original compositions, from 60 to 144 BPM. FFmpeg combines a sine fundamental, major/minor synthesized chord tones, a BPM-controlled bass pulse and deterministic pink noise, with fades and limiting. Artwork is original generated SVG. No files from the old clone's quarantined media are used.

Duration, channels, sample rate, RMS, peak and spectral centroid are measured from generated PCM. BPM/key are known generator controls. Valence/energy/acousticness are curated synthetic metadata, not measured emotional truth or a trained audio classifier. This distinction is recorded in each track's ingestion metadata.

FFmpeg creates audio-only AAC renditions at target 96 and 192 kbps, a master playlist, VOD variant playlists and ~4-second MPEG-TS segments. AAC frame padding means the HLS playback duration is approximately 24.02 seconds. The generated PCM is temporary and removed after each job. Browser codec support determines playback capability.

The worker copies static FFmpeg 7.1.1 binaries from `mwader/static-ffmpeg:7.1.1` (resolved image digest `sha256:11a44711684c0b9f754c047dcd64235b8b52deab251bd0e0a86f22faa160749c`). Build/source/license details are available in [the upstream repository](https://github.com/wader/static-ffmpeg). The generated compositions are original app demo material; FFmpeg and model software retain their respective licenses.

## Real local semantic embeddings

Model: `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, Apache-2.0. The ONNX uint8 CPU export uses the original tokenizer, attention-mask mean pooling and L2 normalization to produce 384-dimensional vectors. `embedding_version` distinguishes the quantized export from other MiniLM runtimes. This is not random/hash embedding and does not call a hosted service.

The build downloads the ONNX file and tokenizer once and validates the ONNX SHA-256 and tokenizer Git blob hash from `infra/models/manifest.json`. Inference loads only bundled local files. No Hugging Face token is required. A missing or mismatched model is an error, not a silent fallback. Production CLAP would require controlled re-embedding and a vector-dimension/index migration.

## Durable and idempotent publication

Track identities are deterministic UUIDs. A recipe/pipeline/embedding revision selects an immutable object prefix and job identity. Redis job IDs plus Postgres advisory locks prevent duplicate concurrent ingestion. Each stage is durable in `ingestion_jobs`. Arq retries failures up to three times with a bounded delay.

Tracks become visible only after all objects verify and a transaction upserts the track/vector and marks the job ready. Existing tracks remain readable during regeneration. Failed uploads may leave unpublished objects in their versioned prefix; retries reuse it. There is no broad bucket cleanup. Old abandoned version cleanup is a future retention/lifecycle concern, not a claim of distributed transactional S3 writes.

The catalog/job Alembic migration was brought forward to Phase 2 because the worker needs durable output. User, history, library and playlist schema/API work remains in Phase 3.

## Private playback

`GET /api/tracks/{id}/stream` issues a short-lived local media token. `GET /api/media/{id}/{asset}` validates its signature, expiry, track identity and object-prefix scope. Master and variant playlists are rewritten so every child playlist and segment carries the scope. Artwork uses the same scoped route. Anonymous direct bucket access is denied. Segment range requests support seeking. Selecting a failed track again requests a fresh URL.

The gateway resolves Docker service names dynamically, so replacing API/web containers does not leave a stale upstream IP. Production uses a CDN with equivalent scoped access rather than making the bucket public. Local example signing/storage secrets are for this demo only; production identities/secrets must be configured separately.

## Product scope

The app contains music controls and a catalog, with no system-design or concept pages. Phase 3 adds demo identity, history/library, mood/recommendation APIs and owned playlist persistence. Phase 4 adds playlist creation, renaming/deletion, track add/remove/reordering, and play/shuffle controls alongside Home, Search and Library. Architecture and trace material stays in developer documentation/tools.
