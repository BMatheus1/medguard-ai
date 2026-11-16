"""Persist the selected limb for new unilateral video analyses."""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("active_side", sa.String(5), nullable=True))


def downgrade():
    op.drop_column("analyses", "active_side")
