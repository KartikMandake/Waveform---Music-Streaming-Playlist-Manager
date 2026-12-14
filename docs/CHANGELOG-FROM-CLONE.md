# Changes from the original clone

Path A: reused React/Vite components, styling and player concepts. The baseline records the working tree before Phase 1, including the existing local S3 and preview changes. Current status is relative to that snapshot, not an authorship claim about the upstream tutorial.

Environment files, dependencies, build outputs and unverified legacy media are excluded from Git. Legacy media is preserved locally in ignored `.legacy-media/`, outside the served app. The legacy Express backend remains in `backend/`; it is not run by Compose. `backend/src/lib/cloudinary.js` was already absent when the baseline was captured.

| Original file | Current file | Status |
| --- | --- | --- |
| `.gitignore` | `.gitignore` | modified |
| `README.md` | `README.md` | modified |
| `backend/.env.sample` | `backend/.env.sample` | kept |
| `backend/.gitignore` | `backend/.gitignore` | kept |
| `backend/package-lock.json` | `backend/package-lock.json` | kept |
| `backend/package.json` | `backend/package.json` | kept |
| `backend/src/controller/admin.controller.js` | `backend/src/controller/admin.controller.js` | kept |
| `backend/src/controller/album.controller.js` | `backend/src/controller/album.controller.js` | kept |
| `backend/src/controller/auth.controller.js` | `backend/src/controller/auth.controller.js` | kept |
| `backend/src/controller/song.controller.js` | `backend/src/controller/song.controller.js` | kept |
| `backend/src/controller/stat.controller.js` | `backend/src/controller/stat.controller.js` | kept |
| `backend/src/controller/user.controller.js` | `backend/src/controller/user.controller.js` | kept |
| `backend/src/index.js` | `backend/src/index.js` | kept |
| `backend/src/lib/db.js` | `backend/src/lib/db.js` | kept |
| `backend/src/lib/s3.js` | `backend/src/lib/s3.js` | kept |
| `backend/src/lib/socket.js` | `backend/src/lib/socket.js` | kept |
| `backend/src/middleware/auth.middleware.js` | `backend/src/middleware/auth.middleware.js` | kept |
| `backend/src/models/album.model.js` | `backend/src/models/album.model.js` | kept |
| `backend/src/models/message.model.js` | `backend/src/models/message.model.js` | kept |
| `backend/src/models/song.model.js` | `backend/src/models/song.model.js` | kept |
| `backend/src/models/user.model.js` | `backend/src/models/user.model.js` | kept |
| `backend/src/routes/admin.route.js` | `backend/src/routes/admin.route.js` | kept |
| `backend/src/routes/album.route.js` | `backend/src/routes/album.route.js` | kept |
| `backend/src/routes/auth.route.js` | `backend/src/routes/auth.route.js` | kept |
| `backend/src/routes/song.route.js` | `backend/src/routes/song.route.js` | kept |
| `backend/src/routes/stat.route.js` | `backend/src/routes/stat.route.js` | kept |
| `backend/src/routes/user.route.js` | `backend/src/routes/user.route.js` | kept |
| `backend/src/seeds/albums.js` | `backend/src/seeds/albums.js` | kept |
| `backend/src/seeds/songs.js` | `backend/src/seeds/songs.js` | kept |
| `backend/test/s3.test.js` | `backend/test/s3.test.js` | kept |
| `docs/AWS_S3_SETUP.md` | `docs/AWS_S3_SETUP.md` | modified |
| `docs/IMPLEMENTATION_PLAN.md` | `docs/IMPLEMENTATION_PLAN.md` | modified |
| `docs/ORIGINAL_README.md` | `docs/ORIGINAL_README.md` | kept |
| `docs/TASKS.md` | `docs/TASKS.md` | modified |
| `frontend/.env.sample` | `apps/web/.env.sample` | modified |
| `frontend/.gitignore` | `apps/web/.gitignore` | kept (moved) |
| `frontend/README.md` | `apps/web/README.md` | modified |
| `frontend/components.json` | `apps/web/components.json` | kept (moved) |
| `frontend/eslint.config.js` | `apps/web/eslint.config.js` | kept (moved) |
| `frontend/index.html` | `apps/web/index.html` | kept (moved) |
| `frontend/package-lock.json` | `apps/web/package-lock.json` | modified |
| `frontend/package.json` | `apps/web/package.json` | modified |
| `frontend/postcss.config.js` | `apps/web/postcss.config.js` | kept (moved) |
| `frontend/public/albums/1.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/albums/2.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/albums/3.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/albums/4.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/1.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/10.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/11.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/12.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/13.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/14.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/15.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/16.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/17.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/18.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/2.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/3.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/4.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/5.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/6.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/7.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/8.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/cover-images/9.jpg` | `not served` | removed from served app; preserved locally |
| `frontend/public/google.png` | `apps/web/public/google.png` | kept (moved) |
| `frontend/public/screenshot-for-readme.png` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/1.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/10.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/11.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/12.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/13.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/14.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/15.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/16.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/17.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/18.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/2.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/3.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/4.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/5.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/6.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/7.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/8.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/songs/9.mp3` | `not served` | removed from served app; preserved locally |
| `frontend/public/spotify.png` | `not served` | removed from served app; preserved locally |
| `frontend/public/vite.svg` | `not served` | removed from served app; preserved locally |
| `frontend/public/waveform.svg` | `apps/web/public/waveform.svg` | kept (moved) |
| `frontend/src/App.tsx` | `apps/web/src/App.tsx` | kept (moved) |
| `frontend/src/LocalPreview.tsx` | `—` | removed |
| `frontend/src/components/SignInOAuthButtons.tsx` | `apps/web/src/components/SignInOAuthButtons.tsx` | kept (moved) |
| `frontend/src/components/Topbar.tsx` | `apps/web/src/components/Topbar.tsx` | kept (moved) |
| `frontend/src/components/skeletons/FeaturedGridSkeleton.tsx` | `apps/web/src/components/skeletons/FeaturedGridSkeleton.tsx` | kept (moved) |
| `frontend/src/components/skeletons/PlaylistSkeleton.tsx` | `apps/web/src/components/skeletons/PlaylistSkeleton.tsx` | kept (moved) |
| `frontend/src/components/skeletons/UsersListSkeleton.tsx` | `apps/web/src/components/skeletons/UsersListSkeleton.tsx` | kept (moved) |
| `frontend/src/components/ui/avatar.tsx` | `apps/web/src/components/ui/avatar.tsx` | kept (moved) |
| `frontend/src/components/ui/button.tsx` | `apps/web/src/components/ui/button.tsx` | kept (moved) |
| `frontend/src/components/ui/card.tsx` | `apps/web/src/components/ui/card.tsx` | kept (moved) |
| `frontend/src/components/ui/dialog.tsx` | `apps/web/src/components/ui/dialog.tsx` | kept (moved) |
| `frontend/src/components/ui/input.tsx` | `apps/web/src/components/ui/input.tsx` | modified |
| `frontend/src/components/ui/resizable.tsx` | `apps/web/src/components/ui/resizable.tsx` | kept (moved) |
| `frontend/src/components/ui/scroll-area.tsx` | `apps/web/src/components/ui/scroll-area.tsx` | kept (moved) |
| `frontend/src/components/ui/select.tsx` | `apps/web/src/components/ui/select.tsx` | kept (moved) |
| `frontend/src/components/ui/slider.tsx` | `apps/web/src/components/ui/slider.tsx` | kept (moved) |
| `frontend/src/components/ui/table.tsx` | `apps/web/src/components/ui/table.tsx` | kept (moved) |
| `frontend/src/components/ui/tabs.tsx` | `apps/web/src/components/ui/tabs.tsx` | kept (moved) |
| `frontend/src/index.css` | `apps/web/src/index.css` | kept (moved) |
| `frontend/src/layout/MainLayout.tsx` | `apps/web/src/layout/MainLayout.tsx` | kept (moved) |
| `frontend/src/layout/components/AudioPlayer.tsx` | `apps/web/src/layout/components/AudioPlayer.tsx` | kept (moved) |
| `frontend/src/layout/components/FriendsActivity.tsx` | `apps/web/src/layout/components/FriendsActivity.tsx` | kept (moved) |
| `frontend/src/layout/components/LeftSidebar.tsx` | `apps/web/src/layout/components/LeftSidebar.tsx` | kept (moved) |
| `frontend/src/layout/components/PlaybackControls.tsx` | `apps/web/src/layout/components/PlaybackControls.tsx` | kept (moved) |
| `frontend/src/lib/axios.ts` | `apps/web/src/lib/axios.ts` | kept (moved) |
| `frontend/src/lib/utils.ts` | `apps/web/src/lib/utils.ts` | kept (moved) |
| `frontend/src/main.tsx` | `apps/web/src/main.tsx` | modified |
| `frontend/src/pages/404/NotFoundPage.tsx` | `apps/web/src/pages/404/NotFoundPage.tsx` | kept (moved) |
| `frontend/src/pages/admin/AdminPage.tsx` | `apps/web/src/pages/admin/AdminPage.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/AddAlbumDialog.tsx` | `apps/web/src/pages/admin/components/AddAlbumDialog.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/AddSongDialog.tsx` | `apps/web/src/pages/admin/components/AddSongDialog.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/AlbumsTabContent.tsx` | `apps/web/src/pages/admin/components/AlbumsTabContent.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/AlbumsTable.tsx` | `apps/web/src/pages/admin/components/AlbumsTable.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/DashboardStats.tsx` | `apps/web/src/pages/admin/components/DashboardStats.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/Header.tsx` | `apps/web/src/pages/admin/components/Header.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/SongsTabContent.tsx` | `apps/web/src/pages/admin/components/SongsTabContent.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/SongsTable.tsx` | `apps/web/src/pages/admin/components/SongsTable.tsx` | kept (moved) |
| `frontend/src/pages/admin/components/StatsCard.tsx` | `apps/web/src/pages/admin/components/StatsCard.tsx` | kept (moved) |
| `frontend/src/pages/album/AlbumPage.tsx` | `apps/web/src/pages/album/AlbumPage.tsx` | kept (moved) |
| `frontend/src/pages/auth-callback/AuthCallbackPage.tsx` | `apps/web/src/pages/auth-callback/AuthCallbackPage.tsx` | kept (moved) |
| `frontend/src/pages/chat/ChatPage.tsx` | `apps/web/src/pages/chat/ChatPage.tsx` | kept (moved) |
| `frontend/src/pages/chat/components/ChatHeader.tsx` | `apps/web/src/pages/chat/components/ChatHeader.tsx` | kept (moved) |
| `frontend/src/pages/chat/components/MessageInput.tsx` | `apps/web/src/pages/chat/components/MessageInput.tsx` | kept (moved) |
| `frontend/src/pages/chat/components/UsersList.tsx` | `apps/web/src/pages/chat/components/UsersList.tsx` | kept (moved) |
| `frontend/src/pages/home/HomePage.tsx` | `apps/web/src/pages/home/HomePage.tsx` | kept (moved) |
| `frontend/src/pages/home/components/FeaturedSection.tsx` | `apps/web/src/pages/home/components/FeaturedSection.tsx` | kept (moved) |
| `frontend/src/pages/home/components/PlayButton.tsx` | `apps/web/src/pages/home/components/PlayButton.tsx` | kept (moved) |
| `frontend/src/pages/home/components/SectionGrid.tsx` | `apps/web/src/pages/home/components/SectionGrid.tsx` | kept (moved) |
| `frontend/src/pages/home/components/SectionGridSkeleton.tsx` | `apps/web/src/pages/home/components/SectionGridSkeleton.tsx` | kept (moved) |
| `frontend/src/providers/AuthProvider.tsx` | `apps/web/src/providers/AuthProvider.tsx` | kept (moved) |
| `frontend/src/stores/useAuthStore.ts` | `apps/web/src/stores/useAuthStore.ts` | kept (moved) |
| `frontend/src/stores/useChatStore.ts` | `apps/web/src/stores/useChatStore.ts` | kept (moved) |
| `frontend/src/stores/useMusicStore.ts` | `apps/web/src/stores/useMusicStore.ts` | kept (moved) |
| `frontend/src/stores/usePlayerStore.ts` | `apps/web/src/stores/usePlayerStore.ts` | kept (moved) |
| `frontend/src/types/index.ts` | `apps/web/src/types/index.ts` | kept (moved) |
| `frontend/src/vite-env.d.ts` | `apps/web/src/vite-env.d.ts` | kept (moved) |
| `frontend/tailwind.config.js` | `apps/web/tailwind.config.js` | kept (moved) |
| `frontend/tsconfig.app.json` | `apps/web/tsconfig.app.json` | kept (moved) |
| `frontend/tsconfig.json` | `apps/web/tsconfig.json` | kept (moved) |
| `frontend/tsconfig.node.json` | `apps/web/tsconfig.node.json` | kept (moved) |
| `frontend/vite.config.ts` | `apps/web/vite.config.ts` | modified |
| `package-lock.json` | `package-lock.json` | kept |
| `package.json` | `package.json` | modified |
| `—` | `.dockerignore` | created |
| `—` | `.env.example` | created |
| `—` | `.gitattributes` | created |
| `—` | `.github/workflows/deploy.yml` | created |
| `—` | `Makefile` | created |
| `—` | `apps/api/.env.example` | created |
| `—` | `apps/api/Dockerfile` | created |
| `—` | `apps/api/alembic.ini` | created |
| `—` | `apps/api/alembic/README.md` | created |
| `—` | `apps/api/alembic/env.py` | created |
| `—` | `apps/api/alembic/versions/0001_catalog_ingestion.py` | created |
| `—` | `apps/api/alembic/versions/0002_user_features.py` | created |
| `—` | `apps/api/pyproject.toml` | created |
| `—` | `apps/api/requirements-dev.txt` | created |
| `—` | `apps/api/requirements-ml.txt` | created |
| `—` | `apps/api/requirements.txt` | created |
| `—` | `apps/api/tests/test_bucket_bootstrap.py` | created |
| `—` | `apps/api/tests/test_deployment.py` | created |
| `—` | `apps/api/tests/test_health.py` | created |
| `—` | `apps/api/tests/test_phase2_audio.py` | created |
| `—` | `apps/api/tests/test_phase2_media.py` | created |
| `—` | `apps/api/tests/test_phase3_integration.py` | created |
| `—` | `apps/api/tests/test_phase3_logic.py` | created |
| `—` | `apps/api/tests/test_phase5_operations.py` | created |
| `—` | `apps/api/waveform/__init__.py` | created |
| `—` | `apps/api/waveform/auth/__init__.py` | created |
| `—` | `apps/api/waveform/auth/demo.py` | created |
| `—` | `apps/api/waveform/auth/models.py` | created |
| `—` | `apps/api/waveform/auth/oidc.py` | created |
| `—` | `apps/api/waveform/auth/router.py` | created |
| `—` | `apps/api/waveform/auth/security.py` | created |
| `—` | `apps/api/waveform/bootstrap.py` | created |
| `—` | `apps/api/waveform/catalog/__init__.py` | created |
| `—` | `apps/api/waveform/catalog/ingestion.py` | created |
| `—` | `apps/api/waveform/catalog/media.py` | created |
| `—` | `apps/api/waveform/catalog/models.py` | created |
| `—` | `apps/api/waveform/catalog/recipes.py` | created |
| `—` | `apps/api/waveform/catalog/router.py` | created |
| `—` | `apps/api/waveform/catalog/serialize.py` | created |
| `—` | `apps/api/waveform/core/__init__.py` | created |
| `—` | `apps/api/waveform/core/config.py` | created |
| `—` | `apps/api/waveform/core/database.py` | created |
| `—` | `apps/api/waveform/core/engine.py` | created |
| `—` | `apps/api/waveform/core/health.py` | created |
| `—` | `apps/api/waveform/core/logging.py` | created |
| `—` | `apps/api/waveform/core/privacy.py` | created |
| `—` | `apps/api/waveform/core/rate_limit.py` | created |
| `—` | `apps/api/waveform/core/resources.py` | created |
| `—` | `apps/api/waveform/core/storage.py` | created |
| `—` | `apps/api/waveform/core/telemetry.py` | created |
| `—` | `apps/api/waveform/history/__init__.py` | created |
| `—` | `apps/api/waveform/history/models.py` | created |
| `—` | `apps/api/waveform/history/router.py` | created |
| `—` | `apps/api/waveform/history/service.py` | created |
| `—` | `apps/api/waveform/library/__init__.py` | created |
| `—` | `apps/api/waveform/library/models.py` | created |
| `—` | `apps/api/waveform/library/playlists.py` | created |
| `—` | `apps/api/waveform/library/router.py` | created |
| `—` | `apps/api/waveform/main.py` | created |
| `—` | `apps/api/waveform/mood/__init__.py` | created |
| `—` | `apps/api/waveform/mood/models.py` | created |
| `—` | `apps/api/waveform/mood/parser.py` | created |
| `—` | `apps/api/waveform/mood/router.py` | created |
| `—` | `apps/api/waveform/mood/service.py` | created |
| `—` | `apps/api/waveform/recommend/__init__.py` | created |
| `—` | `apps/api/waveform/recommend/embedding.py` | created |
| `—` | `apps/api/waveform/recommend/rerank.py` | created |
| `—` | `apps/api/waveform/recommend/router.py` | created |
| `—` | `apps/api/waveform/recommend/service.py` | created |
| `—` | `apps/api/waveform/seed.py` | created |
| `—` | `apps/api/waveform/server.py` | created |
| `—` | `apps/web/Dockerfile` | created |
| `—` | `apps/web/src/CatalogApp.tsx` | created |
| `—` | `apps/web/src/listener/ListenerApp.tsx` | created |
| `—` | `apps/web/src/listener/PlayerBar.tsx` | created |
| `—` | `apps/web/src/listener/Visualizer.tsx` | created |
| `—` | `apps/web/src/listener/VoiceInput.tsx` | created |
| `—` | `apps/web/src/listener/api.ts` | created |
| `—` | `apps/web/src/listener/events.ts` | created |
| `—` | `apps/web/src/listener/identity.ts` | created |
| `—` | `apps/web/src/listener/listener.css` | created |
| `—` | `apps/web/src/listener/palette.ts` | created |
| `—` | `apps/web/src/listener/player.ts` | created |
| `—` | `apps/web/src/listener/speech.ts` | created |
| `—` | `apps/web/src/listener/types.ts` | created |
| `—` | `apps/worker/README.md` | created |
| `—` | `apps/worker/pyproject.toml` | created |
| `—` | `apps/worker/waveform_worker/__init__.py` | created |
| `—` | `apps/worker/waveform_worker/audio.py` | created |
| `—` | `apps/worker/waveform_worker/ingestion.py` | created |
| `—` | `apps/worker/waveform_worker/operator.py` | created |
| `—` | `apps/worker/waveform_worker/settings.py` | created |
| `—` | `backend/LEGACY.md` | created |
| `—` | `compose.yaml` | created |
| `—` | `docs/BACKEND_API.md` | created |
| `—` | `docs/CHANGELOG-FROM-CLONE.md` | created |
| `—` | `docs/INGESTION.md` | created |
| `—` | `docs/LISTENER.md` | created |
| `—` | `docs/adr/0001-reuse-react-frontend.md` | created |
| `—` | `docs/adr/0002-modular-api-and-worker.md` | created |
| `—` | `docs/adr/0003-original-catalog-and-local-minilm.md` | created |
| `—` | `docs/adr/0003-owned-data-and-recommendations.md` | created |
| `—` | `docs/adr/0004-listener-state-and-audio.md` | created |
| `—` | `docs/adr/0005-visualizer-speech-privacy-and-operations.md` | created |
| `—` | `docs/adr/0006-independent-generated-media.md` | created |
| `—` | `docs/adr/0007-render-r2-and-gated-delivery.md` | created |
| `—` | `docs/architecture.md` | created |
| `—` | `docs/artifacts/clone-baseline.json` | created |
| `—` | `docs/artifacts/docker-storage-migration.md` | created |
| `—` | `docs/artifacts/phase-1-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-1-desktop.png` | created |
| `—` | `docs/artifacts/phase-1-file-manifest.json` | created |
| `—` | `docs/artifacts/phase-1-mobile.png` | created |
| `—` | `docs/artifacts/phase-1-report.md` | created |
| `—` | `docs/artifacts/phase-1-runtime-checks.json` | created |
| `—` | `docs/artifacts/phase-1-services.json` | created |
| `—` | `docs/artifacts/phase-2-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-2-desktop-full.png` | created |
| `—` | `docs/artifacts/phase-2-desktop.png` | created |
| `—` | `docs/artifacts/phase-2-file-manifest.json` | created |
| `—` | `docs/artifacts/phase-2-mobile-full.png` | created |
| `—` | `docs/artifacts/phase-2-mobile.png` | created |
| `—` | `docs/artifacts/phase-2-report.md` | created |
| `—` | `docs/artifacts/phase-2-runtime-checks.json` | created |
| `—` | `docs/artifacts/phase-2-services.json` | created |
| `—` | `docs/artifacts/phase-3-ann-plan.json` | created |
| `—` | `docs/artifacts/phase-3-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-3-desktop-full.png` | created |
| `—` | `docs/artifacts/phase-3-desktop.png` | created |
| `—` | `docs/artifacts/phase-3-file-manifest.json` | created |
| `—` | `docs/artifacts/phase-3-mobile-full.png` | created |
| `—` | `docs/artifacts/phase-3-mobile.png` | created |
| `—` | `docs/artifacts/phase-3-report.md` | created |
| `—` | `docs/artifacts/phase-3-runtime-checks.json` | created |
| `—` | `docs/artifacts/phase-4-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-4-desktop-full.png` | created |
| `—` | `docs/artifacts/phase-4-desktop.png` | created |
| `—` | `docs/artifacts/phase-4-file-manifest.json` | created |
| `—` | `docs/artifacts/phase-4-mobile-full.png` | created |
| `—` | `docs/artifacts/phase-4-mobile.png` | created |
| `—` | `docs/artifacts/phase-4-player-checks.json` | created |
| `—` | `docs/artifacts/phase-4-report.md` | created |
| `—` | `docs/artifacts/phase-4-services.json` | created |
| `—` | `docs/artifacts/phase-5-animated.png` | created |
| `—` | `docs/artifacts/phase-5-api-tests.xml` | created |
| `—` | `docs/artifacts/phase-5-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-5-cache-reset-check.json` | created |
| `—` | `docs/artifacts/phase-5-clean-start-check.json` | created |
| `—` | `docs/artifacts/phase-5-evaluation.json` | created |
| `—` | `docs/artifacts/phase-5-fallback.png` | created |
| `—` | `docs/artifacts/phase-5-file-manifest.json` | created |
| `—` | `docs/artifacts/phase-5-identity-browser-checks.json` | created |
| `—` | `docs/artifacts/phase-5-memory-check.json` | created |
| `—` | `docs/artifacts/phase-5-npm-audit.json` | created |
| `—` | `docs/artifacts/phase-5-presigned-browser-check.json` | created |
| `—` | `docs/artifacts/phase-5-privacy-checks.json` | created |
| `—` | `docs/artifacts/phase-5-python-audit.json` | created |
| `—` | `docs/artifacts/phase-5-reduced.png` | created |
| `—` | `docs/artifacts/phase-5-report.md` | created |
| `—` | `docs/demo-script.md` | created |
| `—` | `docs/deployment-plan.md` | created |
| `—` | `docs/deployment.md` | created |
| `—` | `docs/privacy.md` | created |
| `—` | `docs/scaling.md` | created |
| `—` | `docs/tradeoffs.md` | created |
| `—` | `infra/docker-compose.yml` | created |
| `—` | `infra/ingest.compose.yaml` | created |
| `—` | `infra/minio/Dockerfile` | created |
| `—` | `infra/minio/bootstrap.py` | created |
| `—` | `infra/models/download.py` | created |
| `—` | `infra/models/manifest.json` | created |
| `—` | `infra/nginx/gateway.conf` | created |
| `—` | `infra/nginx/web.conf` | created |
| `—` | `infra/postgres/001-vector.sql` | created |
| `—` | `render.yaml` | created |
| `—` | `scripts/audit_runtime.py` | created |
| `—` | `scripts/capture_phase1.py` | created |
| `—` | `scripts/capture_phase2.py` | created |
| `—` | `scripts/check_api_memory.py` | created |
| `—` | `scripts/check_clean_start.py` | created |
| `—` | `scripts/check_identity_browser.py` | created |
| `—` | `scripts/check_listener_math.mjs` | created |
| `—` | `scripts/check_phase1.py` | created |
| `—` | `scripts/check_phase2.py` | created |
| `—` | `scripts/check_phase3.py` | created |
| `—` | `scripts/check_phase3_ann.py` | created |
| `—` | `scripts/check_phase4_browser.py` | created |
| `—` | `scripts/check_phase4_player.py` | created |
| `—` | `scripts/check_phase5_browser.py` | created |
| `—` | `scripts/check_phase5_privacy.py` | created |
| `—` | `scripts/check_presigned_browser.py` | created |
| `—` | `scripts/check_redis_reset.py` | created |
| `—` | `scripts/deploy_render.py` | created |
| `—` | `scripts/evaluate_recommendations.py` | created |
| `—` | `scripts/smoke_live.py` | created |
| `—` | `scripts/update_provenance.py` | created |
| `—` | `scripts/validate_blueprint.py` | created |
