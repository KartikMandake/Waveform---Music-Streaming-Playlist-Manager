"""Catalog and ingestion state: the worker needs durable output in Phase 2."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from pgvector.sqlalchemy import Vector

revision = "0001_catalog_ingestion"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("tracks",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(160), nullable=False), sa.Column("artist", sa.String(160), nullable=False),
        sa.Column("album_art_url", sa.Text(), nullable=False), sa.Column("hls_master_url", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False), sa.Column("bpm", sa.Float(), nullable=False),
        sa.Column("key", sa.String(24), nullable=False), sa.Column("valence", sa.Float(), nullable=False),
        sa.Column("energy", sa.Float(), nullable=False), sa.Column("acousticness", sa.Float(), nullable=False),
        sa.Column("tags", pg.JSONB(), nullable=False), sa.Column("embedding", Vector(384), nullable=False),
        sa.Column("embedding_model", sa.String(160), nullable=False), sa.Column("embedding_version", sa.String(160), nullable=False),
        sa.Column("generation_version", sa.String(160), nullable=False), sa.Column("ingestion_metadata", pg.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("valence BETWEEN 0 AND 1 AND energy BETWEEN 0 AND 1 AND acousticness BETWEEN 0 AND 1", name="track_mood_bounds"),
        sa.CheckConstraint("duration_ms > 0 AND bpm > 0", name="track_positive_duration_tempo"),
    )
    op.create_index("tracks_embedding_hnsw", "tracks", ["embedding"], postgresql_using="hnsw", postgresql_with={"m": 16, "ef_construction": 64}, postgresql_ops={"embedding": "vector_cosine_ops"})
    op.create_table("ingestion_jobs",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True), sa.Column("track_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(24), nullable=False), sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"), sa.Column("error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('queued','processing','ready','failed')", name="ingestion_job_status"),
    )
    op.create_index("ix_ingestion_jobs_track_id", "ingestion_jobs", ["track_id"])


def downgrade():
    op.drop_table("ingestion_jobs")
    op.drop_table("tracks")
