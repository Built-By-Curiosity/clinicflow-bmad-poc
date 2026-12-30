"""CLIN-5: cancellation reason and late flag

Revision ID: 0003_cancellation
Revises: 0002_booking
Create Date: 2026-12-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_cancellation"
down_revision = "0002_booking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("appointments", sa.Column("cancel_reason", sa.String(500)))
    op.add_column(
        "appointments",
        sa.Column("cancelled_late", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_check_constraint(
        "ck_appointments_cancel_reason",
        "appointments",
        "(status = 'cancelled') = (cancel_reason IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_appointments_cancelled_late",
        "appointments",
        "status = 'cancelled' OR NOT cancelled_late",
    )


def downgrade() -> None:
    op.drop_column("appointments", "cancelled_late")
    op.drop_column("appointments", "cancel_reason")
