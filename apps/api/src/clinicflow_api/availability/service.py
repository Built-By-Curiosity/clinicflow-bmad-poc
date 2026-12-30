"""When a doctor can be booked."""

from collections.abc import Iterable
from datetime import datetime, time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from clinicflow_api.auth.service import list_doctors, lock_doctors
from clinicflow_api.availability.models import WeeklyHours
from clinicflow_api.core.config import get_settings


class DoctorNotFoundError(Exception):
    """No active doctor has this id."""


def weekly_hours(db: Session, doctor_id: int) -> list[WeeklyHours]:
    if doctor_id not in {doctor.id for doctor in list_doctors(db)}:
        raise DoctorNotFoundError
    return _stored_hours(db, doctor_id)


def replace_weekly_hours(
    db: Session, doctor_id: int, ranges: Iterable[tuple[int, time, time]]
) -> list[WeeklyHours]:
    """Store (weekday, start, end) ranges as the doctor's whole week.

    Existing appointments stay as they are (AD-4).
    """
    # Two saves at once take turns, or both weeks would end up stored.
    if doctor_id not in lock_doctors(db, {doctor_id}):
        raise DoctorNotFoundError
    db.execute(delete(WeeklyHours).where(WeeklyHours.doctor_id == doctor_id))
    db.add_all(
        WeeklyHours(doctor_id=doctor_id, weekday=weekday, start_time=start, end_time=end)
        for weekday, start, end in ranges
    )
    db.flush()
    stored = _stored_hours(db, doctor_id)
    db.commit()
    return stored


def is_bookable(db: Session, doctor_id: int, starts_at: datetime, ends_at: datetime) -> bool:
    """Whether the whole visit falls inside one range of the doctor's weekly hours."""
    clinic_tz = get_settings().clinic_tz
    start, end = starts_at.astimezone(clinic_tz), ends_at.astimezone(clinic_tz)
    if start.date() != end.date():
        return False
    fits = select(WeeklyHours.id).where(
        WeeklyHours.doctor_id == doctor_id,
        WeeklyHours.weekday == start.weekday(),
        WeeklyHours.start_time <= start.time(),
        WeeklyHours.end_time >= end.time(),
        # When the clocks go back during the visit, its end reads earlier than its start.
        WeeklyHours.end_time > start.time(),
    )
    return db.scalars(fits).first() is not None


def _stored_hours(db: Session, doctor_id: int) -> list[WeeklyHours]:
    query = select(WeeklyHours).where(WeeklyHours.doctor_id == doctor_id)
    return list(db.scalars(query.order_by(WeeklyHours.weekday, WeeklyHours.start_time)))
