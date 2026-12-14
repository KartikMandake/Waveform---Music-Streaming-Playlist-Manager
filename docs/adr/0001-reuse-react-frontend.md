# 0001: Reuse the React frontend

Status: accepted in the approved implementation plan.

## Context

The existing clone uses React 18, TypeScript, Vite, Tailwind, React Router and Zustand. It plays file URLs through HTMLAudioElement and does not rely on Spotify playback APIs. The requested migration rule therefore selects Path A.

## Decision

Move the frontend into `apps/web`. Retain suitable primitives, styles, routing and player concepts. Replace its runtime entry point in phases, beginning with an honest infrastructure page. Adapt the home screen, data layer, HLS playback and mobile navigation in their planned phases. Preserve a file-level source manifest.

## Alternatives

- A full rewrite discards useful matching infrastructure without addressing the actual data/audio changes.
- Keeping the old authenticated app as the default would require keys and would misrepresent the new local architecture.

## Consequences

Legacy components remain temporarily in the source tree and may still type-check. They are not evidence that legacy routes/data are part of the new runtime. Remove obsolete dependencies once their reusable components are adapted. Unverified media is not served by the new app.
