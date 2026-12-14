# Using Waveform

Start Docker Desktop, run `docker compose up --build` from the repository, and open **http://localhost:4173**. Returning starts can use `docker compose up`.

Choose **Take it slow** or **Find your energy** for two different local demo profiles. You can also enter a demo email for a fresh library. This is a local prototype: email-only selection does not verify ownership of an email address.

## Listening

Home provides personalized picks, recent tracks with resume positions, and twelve original sessions. Tap artwork to play. Use the bottom player to pause, seek, move backward/forward, or open the queue. Desktop has a volume slider; mobile uses the device volume controls. Playback continues when navigating among Home, Search, Library and playlists.

Search accepts a title or a description such as “rainy evening.” The heart on each track adds or removes it from your saved library. Use its **Playlist** button to add it to an existing collection.

Describe a mood on Home, check the text-processing consent box, then choose **Play Waveform**. Empty text uses your usual mood calibration without saving a transcript. The interface discloses local processing or optional remote AI processing. No API key is required. A strict tempo/recent-play filter may leave an empty queue; try another mood if so.

Each demo session is intentionally about 24 seconds long and generated locally. These are original prototype compositions rather than downloaded commercial recordings.

## Playlists

1. Open **Library → New playlist**, enter a name, and create it.
2. Choose **Add tracks**. Already included tracks show a check mark.
3. Use the up/down buttons in the playlist to change its order; they also work with a keyboard.
4. Use the remove button beside a track to remove its membership.
5. Choose **Play playlist** or **Shuffle** to load its playback queue.
6. Rename the playlist or delete it through the confirmation dialog. Deleting a playlist retains catalog tracks and media.

Every profile owns its playlists, saved tracks and history. The profile button switches listening spaces and resets active playback. Settings changes persist for that profile.

## Settings and recovery

The settings button opens audio quality (`Automatic`, `96 kbps`, `192 kbps`), mood sensitivity, usual energy and usual tone. HLS.js switches renditions in place; native HLS reloads the chosen rendition while retaining the position. Expired media links trigger at most two fresh-URL recoveries before offering a manual retry.

Playback events batch every five seconds and on relevant browser lifecycle events. Unsent batches are stored in this browser by user ID and retry after reconnect with the same idempotency key and payload. The queue is bounded to the latest 500 batches. This is an event-delivery buffer, not offline audio download support. Browser storage restrictions or clearing site data can remove unsent events.

Mood-generated queue IDs live in Postgres and restore after reload without automatically playing. Recent history provides explicit resume actions. If a login expires, the app stops playback and returns to profile selection.

## Development and checks

The application uses reused React/Tailwind primitives, TanStack Query for API data, and Zustand for session and player state. One audio element persists across navigation and profile switches. Its one AudioContext/source/analyser graph exposes normalized bass/mid/high energy for the Phase 5 visualizer; analyser FFT size is 2048.

```powershell
python scripts/check_phase4_browser.py
python scripts/check_phase4_player.py
```

The first script checks real desktop/mobile listener journeys, offline event retries, immutable batches and live frequency data. The second forces the HLS.js path and checks resume, both renditions, simulated expired media responses, next/previous/automatic advance and login expiration. Chrome and Python Playwright are required. The scripts create dedicated local test identities and delete their own test playlists.

Phase 5 is the final development phase: audio-reactive visualization, optional speech, scheduled privacy retention, observability/evaluation/docs and complete release validation. No system-design or concept page belongs to the listener application.
