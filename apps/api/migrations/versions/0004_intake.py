"""CLIN-6: intake answers and the optional patient email

Revision ID: 0004_intake
Revises: 0003_cancellation
Create Date: 2026-12-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_intake"
down_revision = "0003_cancellation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("email", sa.String(254)))
    op.create_table(
        "intakes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False, unique=True
        ),
        sa.Column("reason_for_visit", sa.String(500), nullable=False),
        sa.Column("allergies", sa.String(1000), nullable=False),
        sa.Column("emergency_contact_name", sa.String(200), nullable=False),
        sa.Column("emergency_contact_phone", sa.String(20), nullable=False),
        sa.Column("address", sa.String(500)),
        sa.Column("current_medications", sa.String(1000)),
        sa.Column("known_conditions", sa.String(1000)),
    )


def downgrade() -> None:
    op.drop_table("intakes")
    op.drop_column("patients", "email")
