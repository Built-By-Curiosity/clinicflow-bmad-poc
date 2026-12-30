"""Planning and sending reminders (E06)."""

from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment, AuditEntry
from clinicflow_api.core.clock import Clock
from clinicflow_api.core.logging import error_meta, get_logger
from clinicflow_api.patients.service import has_email
from clinicflow_api.reminders.models import Channel, Reminder, ReminderStatus
from clinicflow_api.reminders.sender import Sender

log = get_logger(__name__)

STANDARD_NOTICE = timedelta(hours=24)


def plan_for_appointment(db: Session, appointment_id: int) -> None:
    """Called when an appointment is booked or moved, in the same transaction.

    Replaces what is still queued. Appointments less than 24 hours ahead get none until CLIN-11.
    """
    appointment = db.get_one(Appointment, appointment_id)
    due_at = appointment.starts_at - STANDARD_NOTICE
    queued = select(Reminder.id).where(
        Reminder.appointment_id == appointment_id,
        Reminder.status == ReminderStatus.QUEUED,
        Reminder.due_at == due_at,
    )
    if db.scalars(queued.limit(1)).first() is not None:
        return  # only the doctor or the length changed; a due reminder must not get lost
    cancel_for_appointment(db, appointment_id)
    # The change that is being made now is always audited before this call.
    changed_at = db.scalars(
        select(AuditEntry.at)
        .where(AuditEntry.appointment_id == appointment_id)
        .order_by(AuditEntry.id.desc())
        .limit(1)
    ).one()
    if due_at < changed_at:
        return
    channels = [Channel.SMS]
    if has_email(db, appointment.patient_id):
        channels.append(Channel.EMAIL)
    db.add_all(
        Reminder(
            appointment_id=appointment_id,
            channel=channel,
            due_at=due_at,
            status=ReminderStatus.QUEUED,
        )
        for channel in channels
    )


def cancel_for_appointment(db: Session, appointment_id: int) -> None:
    """Called when an appointment is cancelled, in the same transaction.

    Waits for a reminder that is being sent at this moment, which then stays sent.
    """
    db.execute(
        update(Reminder)
        .where(Reminder.appointment_id == appointment_id, Reminder.status == ReminderStatus.QUEUED)
        .values(status=ReminderStatus.CANCELLED)
    )


def queued_count(db: Session, appointment_ids: set[int]) -> int:
    """How many reminders of these appointments wait to be sent."""
    query = select(func.count()).where(
        Reminder.appointment_id.in_(appointment_ids), Reminder.status == ReminderStatus.QUEUED
    )
    return db.scalar(query) or 0


def send_due(
    db: Session, sender: Sender, clock: Clock, stopping: Callable[[], bool] = lambda: False
) -> None:
    """Send every reminder that is due, each in its own transaction.

    One that fails stays queued for the next run and does not hold up the others.
    Once `stopping` is true, the rest waits for the next run.
    """
    due = db.scalars(
        select(Reminder.id)
        .where(Reminder.status == ReminderStatus.QUEUED, Reminder.due_at <= clock())
        .order_by(Reminder.due_at, Reminder.id)
    ).all()
    db.commit()
    for reminder_id in due:
        if stopping():
            return
        try:
            _send(db, reminder_id, sender, clock)
            db.commit()
        except Exception as exc:
            db.rollback()
            meta = {"reminder_id": reminder_id, **error_meta(exc)}
            log.error("reminder not sent", extra={"meta": meta})


def _send(db: Session, reminder_id: int, sender: Sender, clock: Clock) -> None:
    reminder = db.scalar(
        select(Reminder)
        # Checked again, because it may have been sent, moved or cancelled since the list was read.
        .where(Reminder.id == reminder_id, Reminder.status == ReminderStatus.QUEUED)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if reminder is None:
        return
    appointment = db.get_one(Appointment, reminder.appointment_id, populate_existing=True)
    now = clock()
    if appointment.starts_at <= now:  # the API was off until it was too late to be of use
        reminder.status = ReminderStatus.CANCELLED
        return
    sender.send(reminder.appointment_id, reminder.channel, now)
    reminder.status = ReminderStatus.SENT
    reminder.sent_at = now
