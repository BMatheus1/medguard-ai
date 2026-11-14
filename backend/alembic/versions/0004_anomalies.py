"""Store structured analysis results."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("anomaly_report", sa.JSON()))
    op.add_column(
        "prescriptions",
        sa.Column("suspended", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade():
    op.drop_column("prescriptions", "suspended")
    op.drop_column("analyses", "anomaly_report")
