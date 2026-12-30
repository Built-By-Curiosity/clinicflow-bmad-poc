"""When a doctor can be booked."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from clinicflow_api.auth.service import list_doctors, lock_doctors
from clinicflow_api.availability.models import TimeOff, WeeklyHours
from clinicflow_api.core.config import get_settings


class DoctorNotFoundError(Exception):
    """No active doctor has this id."""


class TimeOffNotFoundError(Exception):
    """The doctor has no time off with this id."""


class AlreadyOverError(Exception):
    """The time off ended before now."""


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


def time_off(db: Session, doctor_id: int, now: datetime) -> list[TimeOff]:
    """The doctor's time off that is not over yet, in time order."""
    if doctor_id not in {doctor.id for doctor in list_doctors(db)}:
        raise DoctorNotFoundError
    query = select(TimeOff).where(TimeOff.doctor_id == doctor_id, TimeOff.ends_at > now)
    return list(db.scalars(query.order_by(TimeOff.starts_at, TimeOff.id)))


def add_time_off(
    db: Session, doctor_id: int, starts_at: datetime, ends_at: datetime, now: datetime
) -> TimeOff:
    """Existing appointments stay as they are (AD-4)."""
    # Booking holds the doctor too, so it cannot pass its check while this is being stored.
    if doctor_id not in lock_doctors(db, {doctor_id}):
        raise DoctorNotFoundError
    if ends_at <= now:
        raise AlreadyOverError
    block = TimeOff(doctor_id=doctor_id, starts_at=starts_at, ends_at=ends_at)
    db.add(block)
    db.commit()
    return block


def remove_time_off(db: Session, doctor_id: int, time_off_id: int) -> None:
    if doctor_id not in lock_doctors(db, {doctor_id}):
        raise DoctorNotFoundError
    mine = (TimeOff.id == time_off_id, TimeOff.doctor_id == doctor_id)
    if db.scalar(delete(TimeOff).where(*mine).returning(TimeOff.id)) is None:
        raise TimeOffNotFoundError
    db.commit()


@dataclass
class Availability:
    """When one doctor works. The only place that decides whether a visit fits (INV-3)."""

    hours: list[WeeklyHours] = field(default_factory=list)
    time_off: list[TimeOff] = field(default_factory=list)

    def is_off(self, starts_at: datetime, ends_at: datetime) -> bool:
        return any(o.starts_at < ends_at and starts_at < o.ends_at for o in self.time_off)

    def is_working(self, starts_at: datetime, ends_at: datetime) -> bool:
        """Whether the whole visit falls inside one range of the weekly hours."""
        clinic_tz = get_settings().clinic_tz
        start, end = starts_at.astimezone(clinic_tz), ends_at.astimezone(clinic_tz)
        return start.date() == end.date() and any(
            h.weekday == start.weekday()
            # Both ends, because the end reads earlier than the start when the clocks go back.
            and h.start_time <= start.time() < h.end_time
            and end.time() <= h.end_time
            for h in self.hours
        )

    def allows(self, starts_at: datetime, ends_at: datetime) -> bool:
        return self.is_working(starts_at, ends_at) and not self.is_off(starts_at, ends_at)


def availability_of(db: Session, doctor_ids: set[int]) -> dict[int, Availability]:
    found = {doctor_id: Availability() for doctor_id in doctor_ids}
    for hours in db.scalars(select(WeeklyHours).where(WeeklyHours.doctor_id.in_(doctor_ids))):
        found[hours.doctor_id].hours.append(hours)
    for block in db.scalars(select(TimeOff).where(TimeOff.doctor_id.in_(doctor_ids))):
        found[block.doctor_id].time_off.append(block)
    return found


def is_bookable(db: Session, doctor_id: int, starts_at: datetime, ends_at: datetime) -> bool:
    return availability_of(db, {doctor_id})[doctor_id].allows(starts_at, ends_at)


def _stored_hours(db: Session, doctor_id: int) -> list[WeeklyHours]:
    query = select(WeeklyHours).where(WeeklyHours.doctor_id == doctor_id)
    return list(db.scalars(query.order_by(WeeklyHours.weekday, WeeklyHours.start_time)))
