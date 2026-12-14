# Legacy Express backend

This directory preserves the existing Express/MongoDB/Clerk implementation and its AWS S3 changes. Its local `.env` remains private and is not read by the new FastAPI application. Docker builds exclude this directory entirely.

The default Waveform prototype runs `apps/api` and `apps/worker` with local Postgres, Redis, and MinIO. No data is migrated from or written to the existing MongoDB Atlas database.

For historical backend development only: `npm run legacy:dev` from the repository root. The old frontend is now in `apps/web`, where its components are being adapted; it is no longer wired to this backend by default.
