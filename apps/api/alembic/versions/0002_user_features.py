"""Owned user data, ordered playlists, append-only history and mood sessions."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0002_user_features"
down_revision = "0001_catalog_ingestion"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tracks", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_tracks_updated_at", "tracks", ["updated_at"])
    op.create_table("users", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True), sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("current_aura_state", pg.JSONB(), nullable=False, server_default="{}"), sa.Column("preferences", pg.JSONB(), nullable=False, server_default="{}"),
        sa.Column("recommendation_version", sa.BigInteger(), nullable=False, server_default="0"), sa.Column("demo_seeded",sa.Boolean(),nullable=False,server_default=sa.false()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_table("user_tracks", sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("track_id", pg.UUID(as_uuid=True), sa.ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True), sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_table("playlists", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False), sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_playlists_user_id", "playlists", ["user_id"])
    op.create_table("playlist_tracks", sa.Column("playlist_id", pg.UUID(as_uuid=True), sa.ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("track_id", pg.UUID(as_uuid=True), sa.ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True), sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("position >= 0", name="playlist_position_nonnegative"), sa.UniqueConstraint("playlist_id", "position", name="playlist_order_unique", deferrable=True, initially="DEFERRED"))
    op.create_table("listening_events", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("track_id", pg.UUID(as_uuid=True), sa.ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False), sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("position_ms", sa.Integer(), nullable=False), sa.Column("completion_rate", sa.Float(), nullable=False), sa.Column("mood_context", pg.JSONB(), nullable=False, server_default="{}"),
        sa.Column("payload_hash", sa.String(64), nullable=False), sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("event_type IN ('play','skip','complete','like')", name="event_type_valid"), sa.CheckConstraint("position_ms >= 0 AND completion_rate BETWEEN 0 AND 1", name="event_progress_valid"))
    op.create_index("listening_events_user_time", "listening_events", ["user_id", sa.text("occurred_at DESC")])
    op.create_table("event_batches", sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True), sa.Column("idempotency_key", sa.String(100), primary_key=True),
        sa.Column("payload_hash", sa.String(64), nullable=False), sa.Column("result", pg.JSONB(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_table("mood_sessions", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False), sa.Column("parsed", pg.JSONB(), nullable=False), sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("degraded", sa.Boolean(), nullable=False), sa.Column("latency_ms", sa.Float(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("mood_sessions_user_time", "mood_sessions", ["user_id", sa.text("created_at DESC")])


def downgrade():
    for table in ("mood_sessions", "event_batches", "listening_events", "playlist_tracks", "playlists", "user_tracks", "users"):
        op.drop_table(table)
    op.drop_index("ix_tracks_updated_at", table_name="tracks")
    op.drop_column("tracks", "updated_at")
