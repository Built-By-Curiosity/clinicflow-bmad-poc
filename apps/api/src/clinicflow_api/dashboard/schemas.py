from datetime import date, datetime

from pydantic import BaseModel


class DoctorFreeSlots(BaseModel):
    doctor_id: int
    doctor_name: str
    starts: list[datetime]


class FreeSlots(BaseModel):
    """Every active doctor's free 15-minute starts on one clinic-local date."""

    date: date
    doctors: list[DoctorFreeSlots]


class DoctorDayItem(BaseModel):
    id: int
    starts_at: datetime
    length_minutes: int
    patient_name: str
    reason_for_visit: str | None  # as given at registration; not asked again for later visits


class DoctorDay(BaseModel):
    date: date
    appointments: list[DoctorDayItem]


class DailyCounts(BaseModel):
    """Of the appointments scheduled for one clinic-local date."""

    date: date
    appointments: int  # still booked
    cancellations: int
    late_cancellations: int  # also part of cancellations
    reminders_queued: int
