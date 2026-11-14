import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("audio_report", sa.JSON()))


def downgrade():
    op.drop_column("analyses", "audio_report")
