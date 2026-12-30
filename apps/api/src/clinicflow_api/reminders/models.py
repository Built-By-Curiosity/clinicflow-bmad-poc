from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base


class Channel(StrEnum):
    EMAIL = "email"
    SMS = "sms"


class ReminderStatus(StrEnum):
    QUEUED = "queued"
    # Claimed by a scheduler. It stays so when a crash hides whether the message went out.
    SENDING = "sending"
    SENT = "sent"
    CANCELLED = "cancelled"


def _text_enum(values: type[StrEnum], name: str) -> Enum:
    """Text with a CHECK list, so a new value is one migration (AD-13)."""
    return Enum(
        values,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [m.value for m in members],
    )


class Reminder(Base):
    """One planned message to an appointment's patient (AD-10)."""

    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint("(status = 'sent') = (sent_at IS NOT NULL)", name="ck_reminders_sent_at"),
        Index(
            "uq_reminders_queued",
            "appointment_id",
            "channel",
            unique=True,
            postgresql_where=text("status = 'queued'"),
        ),
        Index("ix_reminders_due", "due_at", postgresql_where=text("status = 'queued'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), index=True)
    channel: Mapped[Channel] = mapped_column(_text_enum(Channel, "ck_reminders_channel"))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ReminderStatus] = mapped_column(
        _text_enum(ReminderStatus, "ck_reminders_status")
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
