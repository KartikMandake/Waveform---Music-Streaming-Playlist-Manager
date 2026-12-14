"""Add nullable user_id and is_curated flag for shared curated playlists."""
from alembic import op
import sqlalchemy as sa

revision = "0003_curated_playlists"
down_revision = "0002_user_features"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("playlists", "user_id", nullable=True)
    op.add_column("playlists", sa.Column("is_curated", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("playlists", "is_curated")
    op.alter_column("playlists", "user_id", nullable=False)
