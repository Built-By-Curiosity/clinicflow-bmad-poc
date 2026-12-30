"""CLIN-8: time off per doctor

Revision ID: 0006_time_off
Revises: 0005_weekly_hours
Create Date: 2026-12-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_time_off"
down_revision = "0005_weekly_hours"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "time_off",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id", sa.Integer(), sa.ForeignKey("staff_users.id"), nullable=False, index=True
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("ends_at > starts_at", name="ck_time_off_range"),
    )


def downgrade() -> None:
    op.drop_table("time_off")
