from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

from clinicflow_api.appointments.models import AppointmentStatus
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


class BookAppointmentRequest(BaseModel):
    patient_id: RowId
    doctor_id: RowId
    starts_at: Annotated[AwareDatetime, AfterValidator(_on_the_grid)]
    length_minutes: Literal[15, 30]


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    doctor_id: int
    starts_at: datetime
    length_minutes: int
    status: AppointmentStatus
