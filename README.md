# Waveform

A music streaming and music library manager built with React, TypeScript, Node.js, Express, MongoDB, Clerk, Cloudinary, and Socket.IO.

## Features

- Stream songs with playback controls and volume adjustment.
- Browse albums and curated music sections.
- Manage songs and albums through an admin dashboard.
- Chat in real time and see online users and listening activity.
- View music library statistics.

## Local setup

Install Node.js and npm, and configure MongoDB, Clerk, and Cloudinary accounts.

```powershell
npm ci --prefix backend
npm ci --prefix frontend
Copy-Item backend/.env.sample backend/.env
Copy-Item frontend/.env.sample frontend/.env
```

Fill in both environment files. Set backend `PORT=5000`, `NODE_ENV=development`, the MongoDB connection URI, your admin email, and your Clerk and Cloudinary keys. Set `VITE_CLERK_PUBLISHABLE_KEY` in the frontend environment file. Keep these files private.

Run each command in a separate terminal:

```powershell
npm run dev --prefix backend
npm run dev --prefix frontend
```

Open http://localhost:3000. Optional sample data can be loaded with `npm run seed:songs --prefix backend` and `npm run seed:albums --prefix backend` after configuring the backend environment.

## Production build

```powershell
npm run build
npm start
```

Set the backend `NODE_ENV=production` and configure the environment variables for your hosting environment. The backend serves the compiled frontend.

## Source acknowledgement

Adapted from the Realtime Spotify Application project supplied in `realtime-spotify-clone-master.zip`. The original project references [this tutorial](https://youtu.be/4sbklcQ0EXc). Its original README is preserved in [docs/ORIGINAL_README.md](docs/ORIGINAL_README.md).
