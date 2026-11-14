"""Persist video queue state and technical reports."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("exercise", sa.String(32)))
    op.add_column(
        "analyses", sa.Column("progress", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "analyses", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("analyses", sa.Column("lease_until", sa.DateTime(timezone=True)))
    op.add_column("analyses", sa.Column("claim_token", sa.Uuid()))
    op.add_column("analyses", sa.Column("video_report", sa.JSON()))
    op.create_index("ix_analyses_queue", "analyses", ["modality", "status", "created_at"])


def downgrade():
    op.drop_index("ix_analyses_queue", table_name="analyses")
    for name in ("video_report", "claim_token", "lease_until", "attempts", "progress", "exercise"):
        op.drop_column("analyses", name)
