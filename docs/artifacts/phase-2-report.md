# Phase 2: original music and ingestion

Status: complete. Waveform is running at **http://localhost:4173** with twelve playable original sample tracks. Paused before Phase 3.

## Delivered

- Twelve deterministic 24-second original ambient/electronic compositions and generated SVG covers. No external music dataset, clone recordings or paid keys are needed.
- Real measured PCM features: duration, channels, sample rate, RMS, peak and spectral centroid. BPM/key are generator controls and mood values are curated synthetic labels, explicitly distinguished from measurements.
- FFmpeg AAC HLS at target 96/192 kbps, master/variant playlists and MPEG-TS segments, stored privately in MinIO.
- Actual local MiniLM 384-dimensional normalized embeddings, using a checksum-verified, version-pinned ONNX export. Model execution was tested with runtime network connections blocked.
- Durable tracks and ingestion-job Alembic migration, advisory locks, bounded retries, object integrity metadata, idempotent seeding and missing-object repair.
- Automatic first-run seeding and polling status. The track record is published only after upload verification; repeat seed does not erase records or creation dates.
- Scoped expiring media links for master/variant playlists, segments and artwork, including range requests. Token checks enforce expiry, track scope and asset allowlists. Direct anonymous object access remains denied.
- A listener-facing catalog and a basic native/hls.js player with working play/pause, seeking and sequential playback. The infrastructure landing page was removed; the app contains no architecture/concept pages.
- Dynamic Docker DNS at nginx, fixing stale upstream addresses after container replacement.

## Validation

| Check | Result |
| --- | --- |
| API/unit/generated-audio tests | 24 passed |
| Frontend production build | Passed; hls.js is loaded as a separate lazy chunk |
| Real catalog/media/model/idempotency/repair/warm-start checks | 15 passed |
| Generated catalog | 12 tracks, actual measured features, 384-dimensional normalized vectors |
| HLS playback | Both renditions checked for every track; complete signed stream decoded with FFmpeg |
| Browser playback and seek | Desktop and 390px mobile; playback time advanced and seek to 12 seconds succeeded |
| Browser layout | No horizontal overflow or page exceptions in either viewport |
| Private access | Anonymous bucket requests, unsigned/tampered/expired links and cross-track tokens denied |
| Repair | A deliberately removed generated segment was restored through the worker; catalog identity/metadata preserved |
| Warm restart | API/worker recreated successfully; catalog stayed ready and gateway routing recovered |

The local inference smoke test produced identical-text cosine similarity 1.0 and distinct-query similarity approximately 0.511. This confirms real, nonconstant model execution; it is not a recommendation-quality evaluation. Quality evaluation belongs to the later recommendation phase.

## Artifacts

- [Desktop screenshot](phase-2-desktop.png) and [full catalog view](phase-2-desktop-full.png)
- [390px mobile screenshot](phase-2-mobile.png) and [full mobile view](phase-2-mobile-full.png)
- [Browser playback results](phase-2-browser-checks.json)
- [Runtime checks and measured track metadata](phase-2-runtime-checks.json)
- [Service state](phase-2-services.json)
- [File-level manifest](phase-2-file-manifest.json)
- [Ingestion details and provenance](../INGESTION.md)

## Scope updates and remaining work

The catalog/job migration and a basic player were brought forward so Phase 2 could be validated end to end. Full user identity, history, library, recommendation/mood APIs and playlist persistence remain Phase 3. Playlist creation, rename/delete, add/remove/reorder tracks, playlist detail and play/shuffle controls are scheduled for Phase 4. The final player state/analyser integration and visualizer follow their planned phases.

Technical architecture and observability stay in developer docs/tools. They will not become concept or system-design pages in the application. The first build still needs internet to obtain images/packages/model artifacts; music generation and inference then run locally. Generated mood labels are demo metadata, not learned emotion detection. There is no user upload/admin UI yet; the twelve-track catalog is original demo material.
