"""Restore alert status validation omitted by SQLite batch reflection."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_context().dialect.name == "sqlite":
        for action in ("INSERT", "UPDATE"):
            op.execute(f"""
                CREATE TRIGGER medguard_alert_status_{action.lower()}
                BEFORE {action} ON alerts
                WHEN NEW.status NOT IN ('open', 'in_review', 'resolved')
                BEGIN SELECT RAISE(ABORT, 'Invalid alert status'); END
            """)


def downgrade():
    if op.get_context().dialect.name == "sqlite":
        for action in ("insert", "update"):
            op.execute(f"DROP TRIGGER medguard_alert_status_{action}")
