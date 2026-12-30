"""Read-only views of one clinic-local date."""

from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment, AppointmentStatus
from clinicflow_api.appointments.service import list_day
from clinicflow_api.auth.models import StaffUser
from clinicflow_api.auth.service import list_doctors
from clinicflow_api.availability.service import availability_of
from clinicflow_api.core.clinic_time import clinic_day
from clinicflow_api.dashboard.schemas import DailyCounts
from clinicflow_api.patients.service import reasons_for_visit
from clinicflow_api.reminders import service as reminders

SLOT = timedelta(minutes=15)


def free_slots(db: Session, day: date, now: datetime) -> list[tuple[StaffUser, list[datetime]]]:
    """The starts at which a 15-minute visit can be booked, by the same rules as booking."""
    doctors = list_doctors(db)
    availability = availability_of(db, {doctor.id for doctor in doctors})
    booked = [a for a, _, _ in list_day(db, day) if a.status == AppointmentStatus.BOOKED]
    day_start, day_end = clinic_day(day)
    starts = [day_start + SLOT * n for n in range((day_end - day_start) // SLOT)]

    def is_free(doctor_id: int, start: datetime) -> bool:
        end = start + SLOT
        return (
            start >= now
            and availability[doctor_id].allows(start, end)
            and not any(
                a.doctor_id == doctor_id and a.starts_at < end and start < a.ends_at for a in booked
            )
        )

    return [(d, [start for start in starts if is_free(d.id, start)]) for d in doctors]


def doctor_day(db: Session, doctor_id: int, day: date) -> list[tuple[Appointment, str, str | None]]:
    """The doctor's booked appointments with the patient's name and registration reason."""
    mine = [
        (a, patient_name)
        for a, patient_name, _ in list_day(db, day)
        if a.doctor_id == doctor_id and a.status == AppointmentStatus.BOOKED
    ]
    reasons = reasons_for_visit(db, {a.patient_id for a, _ in mine})
    return [(a, patient_name, reasons.get(a.patient_id)) for a, patient_name in mine]


def daily_counts(db: Session, day: date) -> DailyCounts:
    appointments = [a for a, _, _ in list_day(db, day)]
    cancelled = [a for a in appointments if a.status == AppointmentStatus.CANCELLED]
    return DailyCounts(
        date=day,
        appointments=len(appointments) - len(cancelled),
        cancellations=len(cancelled),
        late_cancellations=sum(a.cancelled_late for a in cancelled),
        reminders_queued=reminders.queued_count(db, {a.id for a in appointments}),
    )
