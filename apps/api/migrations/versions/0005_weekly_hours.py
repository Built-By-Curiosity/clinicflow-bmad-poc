"""CLIN-7: weekly hours per doctor

Revision ID: 0005_weekly_hours
Revises: 0004_intake
Create Date: 2026-12-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_weekly_hours"
down_revision = "0004_intake"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weekly_hours",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id", sa.Integer(), sa.ForeignKey("staff_users.id"), nullable=False, index=True
        ),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekly_hours_weekday"),
        sa.CheckConstraint("end_time > start_time", name="ck_weekly_hours_range"),
    )
    # The seeded doctors were bookable during the opening hours until now, and stay so. The seed
    # script gives hours only to the accounts it creates.
    op.execute(
        "INSERT INTO weekly_hours (doctor_id, weekday, start_time, end_time) "
        "SELECT s.id, h.weekday, h.start_time::time, h.end_time::time FROM staff_users s, "
        "(SELECT generate_series(0, 4) AS weekday, '08:00' AS start_time, '17:00' AS end_time "
        "UNION ALL SELECT 5, '09:00', '13:00') h "
        "WHERE s.role = 'DOCTOR' AND s.email IN ('aisha.rahman@maplegrove.example.com', "
        "'tom.becker@maplegrove.example.com', 'lucia.moreno@maplegrove.example.com')"
    )


def downgrade() -> None:
    op.drop_table("weekly_hours")
