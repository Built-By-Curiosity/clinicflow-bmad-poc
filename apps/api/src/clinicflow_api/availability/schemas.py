from datetime import UTC, datetime, time
from itertools import pairwise
from typing import Annotated, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator


def _whole_minute_on_the_clinic_clock(value: time) -> time:
    if value.tzinfo is not None or value.second or value.microsecond:
        raise ValueError("Time must be hours and minutes in clinic time")
    return value


ClinicClockTime = Annotated[time, AfterValidator(_whole_minute_on_the_clinic_clock)]


class HoursRange(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: Annotated[int, Field(ge=0, le=6, description="Monday is 0")]
    start_time: ClinicClockTime
    end_time: ClinicClockTime

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.end_time <= self.start_time:
            raise ValueError("End must be after start")
        return self


class WeeklySchedule(BaseModel):
    """A doctor's whole week. No ranges means that the doctor cannot be booked."""

    ranges: Annotated[list[HoursRange], Field(max_length=100)]

    @model_validator(mode="after")
    def _ranges_stay_apart(self) -> Self:
        # Touching ranges are refused too: a visit across the seam would fit in neither.
        in_order = sorted(self.ranges, key=lambda r: (r.weekday, r.start_time))
        for one, following in pairwise(in_order):
            if one.weekday == following.weekday and following.start_time <= one.end_time:
                raise ValueError("Ranges on the same day must not overlap or touch")
        return self


def _whole_minute(value: datetime) -> datetime:
    if value.second or value.microsecond:
        raise ValueError("Time must be a whole minute")
    try:
        return value.astimezone(UTC)
    except OverflowError:
        raise ValueError("Time is out of range") from None


Minute = Annotated[AwareDatetime, AfterValidator(_whole_minute)]


class TimeOffRequest(BaseModel):
    starts_at: Minute
    ends_at: Minute

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("End must be after start")
        return self


class TimeOffItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    starts_at: datetime
    ends_at: datetime
