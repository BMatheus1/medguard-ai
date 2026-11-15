"""Index patient timelines used by the fusion worker."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("alerts") as batch:
        batch.create_unique_constraint("uq_alerts_patient_id", ["patient_id", "id"])
    op.create_table(
        "alert_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("note", sa.Text()),
        sa.ForeignKeyConstraint(["patient_id", "alert_id"], ["alerts.patient_id", "alerts.id"]),
    )
    op.create_index("ix_alert_reviews_alert_id", "alert_reviews", ["alert_id"])
    op.create_index("ix_alert_reviews_patient_id", "alert_reviews", ["patient_id"])
    op.create_index(
        "ix_clinical_events_patient_time", "clinical_events", ["patient_id", "timestamp"]
    )


def downgrade():
    op.drop_table("alert_reviews")
    with op.batch_alter_table("alerts") as batch:
        batch.drop_constraint("uq_alerts_patient_id", type_="unique")
    op.drop_index("ix_clinical_events_patient_time", table_name="clinical_events")
