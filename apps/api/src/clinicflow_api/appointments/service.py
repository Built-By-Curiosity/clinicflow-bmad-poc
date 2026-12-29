from datetime import datetime, timedelta

from psycopg.errors import ExclusionViolation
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
from clinicflow_api.auth.service import CurrentStaff, lock_active_doctor
from clinicflow_api.availability import service as availability
from clinicflow_api.patients.service import lock_patient
from clinicflow_api.reminders import service as reminders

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
    # Two clashing inserts can each wait for the other, which PostgreSQL ends with a deadlock
    # error. Locking the doctor, then the patient, makes such requests take turns. The exclusion
    # constraints still decide (AD-2).
    if not lock_active_doctor(db, doctor_id):
        raise NotFoundError("Doctor not found")
    if not lock_patient(db, patient_id):
        raise NotFoundError("Patient not found")
    if starts_at < now:
        raise RefusedError("in the past")
    ends_at = starts_at + timedelta(minutes=length_minutes)
    if not availability.is_bookable(db, doctor_id, starts_at, ends_at):
        raise RefusedError("outside hours")

    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=AppointmentStatus.BOOKED,
    )
    db.add(appointment)
    _flush_or_refuse(db)
    db.add(
        AuditEntry(
            actor_id=by.id,
            action=AuditAction.CREATED,
            appointment_id=appointment.id,
            at=now,
            changed_fields=["patient_id", "doctor_id", "starts_at", "ends_at", "status"],
        )
    )
    reminders.plan_for_appointment(db, appointment.id)
    db.commit()
    return appointment


def _flush_or_refuse(db: Session) -> None:
    """Send the change to the database, whose constraints refuse a clash."""
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, ExclusionViolation):
            raise RefusedError(_CLASH_REASONS[exc.orig.diag.constraint_name or ""]) from None
        raise
