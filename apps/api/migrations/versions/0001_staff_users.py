"""CLIN-2: staff users

Revision ID: 0001_staff_users
Revises:
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_staff_users"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "staff_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("password_hash", sa.String(60), nullable=False),
        sa.Column("disabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint(
            "role IN ('ADMIN', 'DOCTOR', 'RECEPTIONIST')", name="ck_staff_users_role"
        ),
        sa.CheckConstraint("email = lower(email)", name="ck_staff_users_email_lowercase"),
    )


def downgrade() -> None:
    op.drop_table("staff_users")
