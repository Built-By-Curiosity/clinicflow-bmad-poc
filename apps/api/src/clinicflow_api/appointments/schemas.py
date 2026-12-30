from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from clinicflow_api.appointments.models import AppointmentStatus
from clinicflow_api.core.clinic_time import clinic_day
from clinicflow_api.core.config import get_settings

# The id columns are 32-bit integers; a larger number would fail in the query.
RowId = Annotated[int, Field(ge=1, le=2**31 - 1)]


def _on_the_grid(value: datetime) -> datetime:
    """A start on a 15-minute boundary in clinic time, as UTC."""
    try:
        local = value.astimezone(get_settings().clinic_tz)
        value + timedelta(days=1)  # room for the visit's end at the edge of the calendar
    except OverflowError:
        raise ValueError("Start is out of range") from None
    if local.minute % 15 or local.second or local.microsecond:
        raise ValueError("Start must be on a 15-minute boundary")
    return value.astimezone(UTC)


def _has_a_whole_day(value: date) -> date:
    try:
        clinic_day(value)
    except OverflowError:
        raise ValueError("Date is out of range") from None
    return value


ClinicDate = Annotated[date, AfterValidator(_has_a_whole_day)]


class RescheduleRequest(BaseModel):
    doctor_id: RowId
    starts_at: Annotated[AwareDatetime, AfterValidator(_on_the_grid)]
    length_minutes: Literal[15, 30]


class BookAppointmentRequest(RescheduleRequest):
    patient_id: RowId


class CancelRequest(BaseModel):
    reason: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=500, pattern=r"^[^\x00]+$"
        ),
    ]


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    doctor_id: int
    starts_at: datetime
    length_minutes: int
    status: AppointmentStatus
    cancel_reason: str | None
    cancelled_late: bool


class AppointmentListItem(AppointmentResponse):
    patient_name: str
    doctor_name: str
