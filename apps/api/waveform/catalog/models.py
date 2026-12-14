from datetime import datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from waveform.core.database import Base


class Track(Base):
    __tablename__ = "tracks"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    artist: Mapped[str] = mapped_column(String(160))
    album_art_url: Mapped[str] = mapped_column(Text)
    hls_master_url: Mapped[str] = mapped_column(Text)
    duration_ms: Mapped[int] = mapped_column(Integer)
    bpm: Mapped[float] = mapped_column(Float)
    key: Mapped[str] = mapped_column(String(24))
    valence: Mapped[float] = mapped_column(Float)
    energy: Mapped[float] = mapped_column(Float)
    acousticness: Mapped[float] = mapped_column(Float)
    tags: Mapped[list] = mapped_column(JSONB)
    embedding: Mapped[list] = mapped_column(Vector(384), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(160))
    embedding_version: Mapped[str] = mapped_column(String(160))
    generation_version: Mapped[str] = mapped_column(String(160))
    ingestion_metadata: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), index=True)
    __table_args__ = (
        CheckConstraint("valence BETWEEN 0 AND 1 AND energy BETWEEN 0 AND 1 AND acousticness BETWEEN 0 AND 1", name="track_mood_bounds"),
        CheckConstraint("duration_ms > 0 AND bpm > 0", name="track_positive_duration_tempo"),
        Index("tracks_embedding_hnsw", "embedding", postgresql_using="hnsw", postgresql_with={"m": 16, "ef_construction": 64}, postgresql_ops={"embedding": "vector_cosine_ops"}),
    )


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    track_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), index=True)
    status: Mapped[str] = mapped_column(String(24), default="queued")
    stage: Mapped[str] = mapped_column(String(32), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    __table_args__ = (CheckConstraint("status IN ('queued','processing','ready','failed')", name="ingestion_job_status"),)
