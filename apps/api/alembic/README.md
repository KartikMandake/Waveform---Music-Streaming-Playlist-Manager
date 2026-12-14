# Migration boundary

Phase 2 includes the Alembic environment and `0001_catalog_ingestion`: durable tracks with 384-dimensional vectors/HNSW and ingestion job state. The API bootstrap applies migrations before serving. Phase 3 extends this schema with users, history, library and owned playlists. No migration reads or modifies the legacy Atlas database.
