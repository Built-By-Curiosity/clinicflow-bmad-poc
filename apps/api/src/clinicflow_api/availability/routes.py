from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff
from clinicflow_api.availability import service
from clinicflow_api.availability.models import TimeOff, WeeklyHours
from clinicflow_api.availability.schemas import (
    HoursRange,
    TimeOffItem,
    TimeOffRequest,
    WeeklySchedule,
)
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db

require_doctor_or_admin = require_roles(Role.DOCTOR, Role.ADMIN)


def _doctor_in_reach(
    # The id column is a 32-bit integer; a larger number would fail in the query.
    doctor_id: Annotated[int, Path(ge=1, le=2**31 - 1)],
    current: Annotated[CurrentStaff, Depends(require_doctor_or_admin)],
) -> int:
    """The doctor in the path: themselves for a DOCTOR (D-3), anyone for an ADMIN (D-4)."""
    if current.role == Role.DOCTOR and current.id != doctor_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only open your own availability")
    return doctor_id


router = APIRouter(
    prefix="/doctors/{doctor_id}",
    tags=["availability"],
    dependencies=[Depends(require_doctor_or_admin)],
)
DoctorId = Annotated[int, Depends(_doctor_in_reach)]
Db = Annotated[Session, Depends(get_db)]


@contextmanager
def _refusals_as_http_errors() -> Iterator[None]:
    try:
        yield
    except service.DoctorNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found") from None
    except service.TimeOffNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Time off not found") from None
    except service.AlreadyOverError:
        raise HTTPException(status.HTTP_409_CONFLICT, "in the past") from None


def _schedule(hours: list[WeeklyHours]) -> WeeklySchedule:
    return WeeklySchedule(ranges=[HoursRange.model_validate(h) for h in hours])


@router.get("/weekly-hours", response_model=WeeklySchedule)
def read_weekly_hours(doctor_id: DoctorId, db: Db) -> WeeklySchedule:
    with _refusals_as_http_errors():
        return _schedule(service.weekly_hours(db, doctor_id))


@router.put("/weekly-hours", response_model=WeeklySchedule)
def save_weekly_hours(doctor_id: DoctorId, body: WeeklySchedule, db: Db) -> WeeklySchedule:
    ranges = [(r.weekday, r.start_time, r.end_time) for r in body.ranges]
    with _refusals_as_http_errors():
        return _schedule(service.replace_weekly_hours(db, doctor_id, ranges))


@router.get("/time-off", response_model=list[TimeOffItem])
def list_time_off(doctor_id: DoctorId, db: Db, clock: ClockDep) -> list[TimeOff]:
    with _refusals_as_http_errors():
        return service.time_off(db, doctor_id, clock())


@router.post("/time-off", response_model=TimeOffItem, status_code=status.HTTP_201_CREATED)
def add_time_off(doctor_id: DoctorId, body: TimeOffRequest, db: Db, clock: ClockDep) -> TimeOff:
    with _refusals_as_http_errors():
        return service.add_time_off(db, doctor_id, body.starts_at, body.ends_at, clock())


@router.delete("/time-off/{time_off_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_time_off(
    doctor_id: DoctorId, time_off_id: Annotated[int, Path(ge=1, le=2**31 - 1)], db: Db
) -> None:
    with _refusals_as_http_errors():
        service.remove_time_off(db, doctor_id, time_off_id)
