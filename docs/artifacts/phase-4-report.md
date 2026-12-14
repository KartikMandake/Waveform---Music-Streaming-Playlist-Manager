# Phase 4 — complete listener interface

Completed 14 December 2026. Product name: **Waveform**. One final development phase remains in the five-phase plan.

## Delivered

- Responsive Home, Search, Library and playlist detail screens; desktop sidebar and mobile bottom navigation.
- Local profile selection and fresh demo identities; saved tracks; recent/resume actions; persistent quality and mood preferences.
- Playlist creation, rename/delete confirmation, track addition/removal, keyboard-accessible order buttons, ordered playback and shuffle.
- Typed mood input with explicit processing/storage consent, provider-mode disclosure, recommendations and simple explanations.
- TanStack Query API state and invalidation, Zustand session/player state, profile-scoped queries and event delivery.
- One persistent audio element, native HLS/lazy hls.js, pause/play/seek/previous/next/automatic advance, queue sheet, desktop volume and explicit quality selection.
- Bounded signed-link recovery, session-expiration handling, and durable mood-queue restoration without autoplay.
- One lazily activated AudioContext/source/analyser graph with FFT size 2048 and normalized bass/mid/high energy ready for Phase 5.
- Batches of up to 100 playback events, sealed immutable idempotent retries, profile-scoped browser delivery buffer and reconnect/lifecycle flushing.

The interface has no system-design/concept pages or request-trace panels. Original generated catalog/media and backend APIs remain in use.

## Validation

The production Docker frontend build and TypeScript compilation passed. ESLint passed for all new listener modules and the updated entry point. The application was rebuilt and served through the actual gateway on port 4173.

Browser journeys run with Chrome against the real API/database/media services at desktop 1440×1100 and mobile 390×844. They exercise login, saved tracks, every playlist editing/play/shuffle flow, search, mood consent/playback, settings, profile switching, playback/seek and navigation without replacing the audio element. Offline events remain queued and drain after reconnect. Captured batch payloads remain unchanged under a reused idempotency key; each viewport sends actual multi-event batches. Both viewports verify one AudioContext/source, FFT size 2048 and nonzero live frequency data. No page errors or horizontal overflow were found.

A separate browser run forces the hls.js path to verify resume from eight seconds, preferences retained after reload, actual 96/192 rendition requests, recovery from a simulated media 403 by requesting a fresh stream URL, previous/next, automatic advance with a committed completion event, and return to profile selection after a simulated login 401. These are browser response simulations for expiry; the underlying playback and API are real.

The end-of-track check found MSE stopping at the final AAC padding boundary before dispatching `ended`. The player handles the final 50ms boundary for hls.js and guards completion so it records once, advances the queue, and can replay a finished last track.

## Artifacts

- [Desktop/mobile journey results](phase-4-browser-checks.json)
- [Player recovery results](phase-4-player-checks.json)
- [Desktop screenshot](phase-4-desktop.png)
- [Mobile screenshot](phase-4-mobile.png)
- [Service health](phase-4-services.json)
- [File provenance](phase-4-file-manifest.json)
- [Listener guide](../LISTENER.md)
- [State/audio decision record](../adr/0004-listener-state-and-audio.md)

## Phase 5 — final phase

Finish the WebGL2/OKLab visualizer, optional browser speech with typed fallback, scheduled transcript retention, observability, evaluation and remaining technical docs, then complete accessibility/security/resilience/clean-start/offline-warm-start and end-to-end release checks. Native HLS browser coverage beyond the Chrome environment and full release dependency review remain part of final validation. No Phase 6 or 7 remains.

Demo email selection is local-only authentication. The event buffer retries temporary failures but does not download audio for offline listening. No live paid AI calls, cloud resource provisioning, Atlas writes, Git commit or remote push were performed in this phase.
