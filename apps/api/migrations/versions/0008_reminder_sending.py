"""CLIN-11: a reminder is claimed before it is sent

Revision ID: 0008_reminder_sending
Revises: 0007_reminders
Create Date: 2026-12-30
"""

from alembic import op

revision = "0008_reminder_sending"
down_revision = "0007_reminders"
branch_labels = None
depends_on = None


def _allow(statuses: str) -> None:
    op.drop_constraint("ck_reminders_status", "reminders", type_="check")
    op.create_check_constraint("ck_reminders_status", "reminders", f"status IN ({statuses})")


def upgrade() -> None:
    _allow("'queued', 'sending', 'sent', 'cancelled'")


def downgrade() -> None:
    # Not back to queued: the message may have gone out.
    op.execute("UPDATE reminders SET status = 'cancelled' WHERE status = 'sending'")
    _allow("'queued', 'sent', 'cancelled'")
