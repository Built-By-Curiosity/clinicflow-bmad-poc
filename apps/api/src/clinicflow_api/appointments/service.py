from collections.abc import Sequence
from datetime import date, datetime, timedelta

from psycopg.errors import ExclusionViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import (
    DOCTOR_CLASH,
    PATIENT_CLASH,
    Appointment,
    AppointmentStatus,
    AuditAction,
    AuditEntry,
)
from clinicflow_api.auth.service import CurrentStaff, lock_doctors, staff_names
from clinicflow_api.availability import service as availability
from clinicflow_api.core.clinic_time import clinic_day
from clinicflow_api.patients.service import lock_patient, patient_names
from clinicflow_api.reminders import service as reminders

# A cancellation less than this long before the start is late (D-6).
LATE_CANCELLATION = timedelta(hours=24)
_CLASH_REASONS = {DOCTOR_CLASH: "doctor busy", PATIENT_CLASH: "patient busy"}


class NotFoundError(Exception):
    """The message names what was not found."""


class RefusedError(Exception):
    """The appointment is not possible. The message is the reason to show."""


def book(
    db: Session,
    *,
    patient_id: int,
    doctor_id: int,
    starts_at: datetime,
    length_minutes: int,
    by: CurrentStaff,
    now: datetime,
) -> Appointment:
    ends_at = starts_at + timedelta(minutes=length_minutes)
    _lock_and_check_slot(db, {doctor_id}, doctor_id, patient_id, starts_at, ends_at, now)
    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=AppointmentStatus.BOOKED,
    )
    db.add(appointment)
    _flush_or_refuse(db)
    changed = ["patient_id", "doctor_id", "starts_at", "ends_at", "status"]
    _audit(db, appointment, AuditAction.CREATED, changed, by, now)
    reminders.plan_for_appointment(db, appointment.id)
    db.commit()
    return appointment


def reschedule(
    db: Session,
    appointment_id: int,
    *,
    doctor_id: int,
    starts_at: datetime,
    length_minutes: int,
    by: CurrentStaff,
    now: datetime,
) -> Appointment:
    appointment = _lock_changeable(db, appointment_id, now)
    ends_at = starts_at + timedelta(minutes=length_minutes)
    new = {"doctor_id": doctor_id, "starts_at": starts_at, "ends_at": ends_at}
    changed = [field for field, value in new.items() if getattr(appointment, field) != value]
    if not changed:
        raise RefusedError("no change")
    doctors = {appointment.doctor_id, doctor_id}
    _lock_and_check_slot(db, doctors, doctor_id, appointment.patient_id, starts_at, ends_at, now)
    # The constraints compare this row with other rows only, so its own old slot is no clash.
    for field, value in new.items():
        setattr(appointment, field, value)
    _flush_or_refuse(db)
    _audit(db, appointment, AuditAction.RESCHEDULED, changed, by, now)
    reminders.plan_for_appointment(db, appointment.id)
    db.commit()
    return appointment


def cancel(
    db: Session, appointment_id: int, *, reason: str, by: CurrentStaff, now: datetime
) -> Appointment:
    appointment = _lock_changeable(db, appointment_id, now)
    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancel_reason = reason
    appointment.cancelled_late = appointment.starts_at - now < LATE_CANCELLATION
    changed = ["status", "cancel_reason"]
    if appointment.cancelled_late:
        changed.append("cancelled_late")
    _audit(db, appointment, AuditAction.CANCELLED, changed, by, now)
    reminders.cancel_for_appointment(db, appointment.id)
    db.commit()
    return appointment


def list_day(db: Session, day: date) -> list[tuple[Appointment, str, str]]:
    """A clinic-local date's appointments, each with the patient's and the doctor's name."""
    start, end = clinic_day(day)
    appointments = db.scalars(
        select(Appointment)
        .where(Appointment.starts_at >= start, Appointment.starts_at < end)
        .order_by(Appointment.starts_at, Appointment.id)
    ).all()
    return _with_names(db, appointments)


def outside_availability(
    db: Session, now: datetime, doctor_id: int | None = None
) -> list[tuple[Appointment, str, str]]:
    """Booked appointments that no longer fit their doctor's hours or time off (AD-4).

    Those that have started are left out, because they cannot be changed any more.
    """
    query = select(Appointment).where(
        Appointment.status == AppointmentStatus.BOOKED, Appointment.starts_at > now
    )
    if doctor_id is not None:
        query = query.where(Appointment.doctor_id == doctor_id)
    upcoming = db.scalars(query.order_by(Appointment.starts_at, Appointment.id)).all()
    doctors = availability.availability_of(db, {a.doctor_id for a in upcoming})
    return _with_names(
        db, [a for a in upcoming if not doctors[a.doctor_id].allows(a.starts_at, a.ends_at)]
    )


def _with_names(
    db: Session, appointments: Sequence[Appointment]
) -> list[tuple[Appointment, str, str]]:
    """Each appointment with the patient's and the doctor's name."""
    patients = patient_names(db, {a.patient_id for a in appointments})
    doctors = staff_names(db, {a.doctor_id for a in appointments})
    return [(a, patients[a.patient_id], doctors[a.doctor_id]) for a in appointments]


def _lock_changeable(db: Session, appointment_id: int, now: datetime) -> Appointment:
    """Hold an appointment that can still change until the transaction ends."""
    appointment = db.scalar(
        select(Appointment)
        .where(Appointment.id == appointment_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if appointment is None:
        raise NotFoundError("Appointment not found")
    if appointment.status == AppointmentStatus.CANCELLED:
        raise RefusedError("already cancelled")
    if appointment.starts_at <= now:
        raise RefusedError("already started")
    return appointment


def _lock_and_check_slot(
    db: Session,
    doctors_to_lock: set[int],
    doctor_id: int,
    patient_id: int,
    starts_at: datetime,
    ends_at: datetime,
    now: datetime,
) -> None:
    """Everything but the clash itself, which the exclusion constraints decide (AD-2).

    Two clashing writes can each wait for the other, which PostgreSQL ends with a deadlock error.
    Locking the doctors, then the patient, makes such requests take turns. A move locks the old
    doctor as well as the new one, because it also changes the old doctor's row.
    """
    if doctor_id not in lock_doctors(db, doctors_to_lock):
        raise NotFoundError("Doctor not found")
    if not lock_patient(db, patient_id):
        raise NotFoundError("Patient not found")
    if starts_at < now:
        raise RefusedError("in the past")
    if not availability.is_bookable(db, doctor_id, starts_at, ends_at):
        is_off = availability.availability_of(db, {doctor_id})[doctor_id].is_off(starts_at, ends_at)
        raise RefusedError("outside availability" if is_off else "outside hours")


def _audit(
    db: Session,
    appointment: Appointment,
    action: AuditAction,
    changed_fields: list[str],
    by: CurrentStaff,
    now: datetime,
) -> None:
    db.add(
        AuditEntry(
            actor_id=by.id,
            action=action,
            appointment_id=appointment.id,
            at=now,
            changed_fields=changed_fields,
        )
    )


def _flush_or_refuse(db: Session) -> None:
    """Send the change to the database, whose constraints refuse a clash."""
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, ExclusionViolation):
            raise RefusedError(_CLASH_REASONS[exc.orig.diag.constraint_name or ""]) from None
        raise
