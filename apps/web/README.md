# Waveform web app

Reused React 18, TypeScript, Vite, Tailwind and Radix components from the original clone. The current entry point is `src/CatalogApp.tsx`, a listener-facing catalog with real signed HLS playback. Original reusable components remain available for adaptation in Phase 4.

From the repository root, `npm ci --prefix apps/web` installs dependencies and `npm run dev` starts the frontend on http://localhost:5173. It proxies `/api` to the Compose gateway at http://127.0.0.1:4173. Use `WAVEFORM_DEV_API_TARGET` for a host-run API. Run `npm run build` for the production bundle.

No Clerk key is required. Audio is played through HTMLAudioElement with native HLS or lazily loaded hls.js. The former infrastructure landing page has been removed. No architecture/concept routes are exposed. Unverified media and old logo assets are outside the served directory. See the root README for full-stack startup and phase reports.
