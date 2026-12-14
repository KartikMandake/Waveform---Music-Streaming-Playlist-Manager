# ADR 0004: Listener state, event delivery and one audio graph

Status: accepted, Phase 4.

## Decision

Reuse React 18, Vite, Tailwind conventions, Lucide and Zustand from the clone. Add TanStack Query 5 for authenticated server data and explicit invalidation. React Router changes listener routes while the player stays mounted outside the screen component. User-specific query keys and cache clearing prevent one profile's data from appearing in another profile's screen.

Keep one audio element and one lazily activated AudioContext/source/analyser graph across navigation and profile changes. hls.js is lazy-loaded when native HLS is unavailable. Explicit rendition selection uses bitrate order because FFmpeg's advertised HLS bandwidth includes overhead. Fresh URL recovery is bounded; resume and signed-link refresh retain position. Profile changes reset active playback; durable mood queues restore without autoplay.

Playback events are grouped into batches of at most 100 and sealed before transmission. A sealed batch's key and payload never change, including after connection failure. Browser storage is scoped by user ID; flushing captures the corresponding user's token. A bounded delivery buffer and server idempotency handle retries. Redis and Postgres remain backend concerns rather than frontend implementation panels.

## Consequences

Navigation does not recreate the audio graph or restart playback. A single analyser supplies the later shader's normalized bands. The local buffer supports temporary connection failures but does not download music or guarantee delivery after browser storage is cleared. Demo authentication remains local-only. Complete accessibility, privacy retention, visualization, speech and release checks finish in Phase 5.

Implementation reference: [TanStack Query provider](https://tanstack.com/query/latest/docs/framework/react/reference/functions/QueryClientProvider).
