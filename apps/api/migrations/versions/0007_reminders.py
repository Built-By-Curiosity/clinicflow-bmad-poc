"""CLIN-10: planned and sent reminders

Revision ID: 0007_reminders
Revises: 0006_time_off
Create Date: 2026-12-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_reminders"
down_revision = "0006_time_off"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reminders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "appointment_id",
            sa.Integer(),
            sa.ForeignKey("appointments.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("channel IN ('email', 'sms')", name="ck_reminders_channel"),
        sa.CheckConstraint("status IN ('queued', 'sent', 'cancelled')", name="ck_reminders_status"),
        sa.CheckConstraint(
            "(status = 'sent') = (sent_at IS NOT NULL)", name="ck_reminders_sent_at"
        ),
    )
    queued = sa.text("status = 'queued'")
    op.create_index(
        "uq_reminders_queued",
        "reminders",
        ["appointment_id", "channel"],
        unique=True,
        postgresql_where=queued,
    )
    op.create_index("ix_reminders_due", "reminders", ["due_at"], postgresql_where=queued)


def downgrade() -> None:
    op.drop_table("reminders")
