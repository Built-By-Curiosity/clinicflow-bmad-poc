"""CLIN-4: patients, appointments without clashes, audit entries

Revision ID: 0002_booking
Revises: 0001_staff_users
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_booking"
down_revision = "0001_staff_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lets the exclusion constraints compare plain ids (=) next to time ranges (&&).
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
    )
    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("staff_users.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.CheckConstraint("status IN ('booked', 'cancelled')", name="ck_appointments_status"),
        sa.CheckConstraint(
            "ends_at - starts_at IN (interval '15 minutes', interval '30 minutes')",
            name="ck_appointments_length",
        ),
    )
    for column in ("doctor", "patient"):
        op.execute(
            f"ALTER TABLE appointments ADD CONSTRAINT ex_appointments_{column}_clash "
            f"EXCLUDE USING gist ({column}_id WITH =, tstzrange(starts_at, ends_at) WITH &&) "
            "WHERE (status = 'booked')"
        )
    op.create_table(
        "audit_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("staff_users.id"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column(
            "appointment_id",
            sa.Integer(),
            sa.ForeignKey("appointments.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_fields", postgresql.ARRAY(sa.Text()), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_entries")
    op.drop_table("appointments")
    op.drop_table("patients")
    # btree_gist stays: it may have been there before this revision.
