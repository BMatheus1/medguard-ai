"""Initial demonstrative clinical schema."""

import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def uid(name, nullable=False):
    return sa.Column(name, sa.Uuid(), nullable=nullable, primary_key=name == "id")


def field(name, type_, nullable=False):
    return sa.Column(name, type_, nullable=nullable)


def timestamp(name, nullable=False):
    return field(name, sa.DateTime(timezone=True), nullable)


def clinical_table(name, *columns):
    op.create_table(
        name,
        uid("id"),
        uid("patient_id"),
        *columns,
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
    )
    op.create_index(f"ix_{name}_patient_id", name, ["patient_id"])


def within_patient(field_name, target):
    return sa.ForeignKeyConstraint(
        ["patient_id", field_name], [f"{target}.patient_id", f"{target}.id"]
    )


def upgrade():
    op.create_table(
        "patients",
        uid("id"),
        field("owner", sa.String(80)),
        field("name", sa.String(120)),
        field("birth_date", sa.Date()),
        field("sex", sa.String(24), True),
        field("record_code", sa.String(32)),
        timestamp("created_at"),
        field("monitoring", sa.Boolean()),
        sa.UniqueConstraint("owner", "record_code"),
    )
    op.create_index("ix_patients_owner", "patients", ["owner"])
    clinical_table(
        "uploaded_files",
        field("filename", sa.String(180)),
        field("mime", sa.String(64)),
        field("size", sa.Integer()),
        field("storage_key", sa.String(36)),
        timestamp("created_at"),
        sa.UniqueConstraint("patient_id", "id"),
        sa.UniqueConstraint("storage_key"),
    )
    clinical_table(
        "analyses",
        uid("file_id", True),
        field("modality", sa.String(24)),
        field("status", sa.String(24)),
        timestamp("created_at"),
        timestamp("completed_at", True),
        field("error", sa.Text(), True),
        sa.UniqueConstraint("patient_id", "id"),
        within_patient("file_id", "uploaded_files"),
    )
    clinical_table(
        "clinical_events",
        uid("analysis_id", True),
        field("modality", sa.String(24)),
        field("event_type", sa.String(80)),
        timestamp("timestamp"),
        field("severity", sa.String(16)),
        field("evidence", sa.JSON()),
        field("source", sa.String(24)),
        field("algorithm_version", sa.String(40), True),
        sa.UniqueConstraint("patient_id", "id"),
        within_patient("analysis_id", "analyses"),
    )
    op.create_index("ix_clinical_events_timestamp", "clinical_events", ["timestamp"])
    clinical_table(
        "alerts",
        uid("event_id"),
        field("severity", sa.String(16)),
        field("description", sa.Text()),
        field("status", sa.String(16)),
        field("notes", sa.JSON()),
        timestamp("created_at"),
        timestamp("resolved_at", True),
        within_patient("event_id", "clinical_events"),
        sa.CheckConstraint("status in ('open', 'in_review', 'resolved')"),
    )
    for column in ("event_id", "severity", "status"):
        op.create_index(f"ix_alerts_{column}", "alerts", [column])
    clinical_table(
        "vital_signs",
        timestamp("timestamp"),
        field("heart_rate", sa.Integer()),
        field("systolic", sa.Integer()),
        field("diastolic", sa.Integer()),
        field("spo2", sa.Integer()),
        field("source", sa.String(24)),
    )
    op.create_index("ix_vital_signs_timestamp", "vital_signs", ["timestamp"])
    clinical_table(
        "prescriptions",
        field("medication", sa.String(120)),
        field("dose", sa.String(80)),
        field("frequency", sa.String(80)),
        field("start_date", sa.Date()),
        field("end_date", sa.Date(), True),
        field("changes", sa.JSON()),
    )


def downgrade():
    for table in (
        "prescriptions",
        "vital_signs",
        "alerts",
        "clinical_events",
        "analyses",
        "uploaded_files",
        "patients",
    ):
        op.drop_table(table)
