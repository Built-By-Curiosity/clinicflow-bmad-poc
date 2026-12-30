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
SHORT_NOTICE = timedelta(hours=2)  # for appointments made less than STANDARD_NOTICE ahead


def plan_for_appointment(db: Session, appointment_id: int) -> None:
    """Called when an appointment is booked or moved, in the same transaction.

    Replaces what has not been sent. A change of doctor or length alone changes no reminder.
    """
    # The change that is being made now is always audited before this call.
    change = db.scalars(
        select(AuditEntry)
        .where(AuditEntry.appointment_id == appointment_id)
        .order_by(AuditEntry.id.desc())
        .limit(1)
    ).one()
    if "starts_at" not in change.changed_fields:
        return
    cancel_for_appointment(db, appointment_id)
    appointment = db.get_one(Appointment, appointment_id)
    ahead = appointment.starts_at - change.at
    if ahead < SHORT_NOTICE:
        return
    due_at = appointment.starts_at - (STANDARD_NOTICE if ahead >= STANDARD_NOTICE else SHORT_NOTICE)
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
        .where(
            Reminder.appointment_id == appointment_id,
            Reminder.status.in_((ReminderStatus.QUEUED, ReminderStatus.SENDING)),
        )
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
    """Send every reminder that is due, each at most once (E06-REQ-11).

    One that the sender refuses is queued again for the next run and does not hold up the others.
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
            if _claim(db, reminder_id, clock):
                _send(db, reminder_id, sender, clock)
        except Exception as exc:
            db.rollback()
            meta = {"reminder_id": reminder_id, **error_meta(exc)}
            log.error("reminder failed or not recorded", extra={"meta": meta})


def _claim(db: Session, reminder_id: int, clock: Clock) -> bool:
    """Save that this run sends the reminder, before it does.

    After a crash or a database error nobody can tell whether the message went out, so a claimed
    one is never retried.
    """
    # Checked again, because it may have been sent, moved or cancelled since the list was read.
    reminder = _lock(db, reminder_id, ReminderStatus.QUEUED, skip_locked=True)
    if reminder is None:
        db.commit()
        return False
    appointment = db.get_one(Appointment, reminder.appointment_id, populate_existing=True)
    # Cancelled when the API was off until it was too late to be of use.
    in_time = appointment.starts_at > clock()
    reminder.status = ReminderStatus.SENDING if in_time else ReminderStatus.CANCELLED
    db.commit()
    return in_time


def _send(db: Session, reminder_id: int, sender: Sender, clock: Clock) -> None:
    """Send a claimed reminder. The lock makes a cancellation win now or wait until it is sent."""
    reminder = _lock(db, reminder_id, ReminderStatus.SENDING)
    if reminder is None:  # cancelled or moved since the claim
        db.commit()
        return
    now = clock()
    try:
        sender.send(reminder.appointment_id, reminder.channel, now)
    except Exception:
        reminder.status = ReminderStatus.QUEUED
        db.commit()
        raise
    reminder.status = ReminderStatus.SENT
    reminder.sent_at = now
    db.commit()


def _lock(
    db: Session, reminder_id: int, status: ReminderStatus, *, skip_locked: bool = False
) -> Reminder | None:
    return db.scalar(
        select(Reminder)
        .where(Reminder.id == reminder_id, Reminder.status == status)
        .with_for_update(skip_locked=skip_locked)
        .execution_options(populate_existing=True)
    )
