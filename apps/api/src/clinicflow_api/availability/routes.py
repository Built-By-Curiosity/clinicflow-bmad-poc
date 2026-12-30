from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff
from clinicflow_api.availability import service
from clinicflow_api.availability.models import WeeklyHours
from clinicflow_api.availability.schemas import HoursRange, WeeklySchedule
from clinicflow_api.db import get_db

require_doctor_or_admin = require_roles(Role.DOCTOR, Role.ADMIN)


def _doctor_in_reach(
    # The id column is a 32-bit integer; a larger number would fail in the query.
    doctor_id: Annotated[int, Path(ge=1, le=2**31 - 1)],
    current: Annotated[CurrentStaff, Depends(require_doctor_or_admin)],
) -> int:
    """The doctor in the path: themselves for a DOCTOR (D-3), anyone for an ADMIN (D-4)."""
    if current.role == Role.DOCTOR and current.id != doctor_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only open your own hours")
    return doctor_id


router = APIRouter(
    prefix="/doctors/{doctor_id}/weekly-hours",
    tags=["availability"],
    dependencies=[Depends(require_doctor_or_admin)],
)
DoctorId = Annotated[int, Depends(_doctor_in_reach)]
Db = Annotated[Session, Depends(get_db)]


def _schedule(hours: list[WeeklyHours]) -> WeeklySchedule:
    return WeeklySchedule(ranges=[HoursRange.model_validate(h) for h in hours])


@router.get("", response_model=WeeklySchedule)
def read_weekly_hours(doctor_id: DoctorId, db: Db) -> WeeklySchedule:
    try:
        return _schedule(service.weekly_hours(db, doctor_id))
    except service.DoctorNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found") from None


@router.put("", response_model=WeeklySchedule)
def save_weekly_hours(doctor_id: DoctorId, body: WeeklySchedule, db: Db) -> WeeklySchedule:
    ranges = [(r.weekday, r.start_time, r.end_time) for r in body.ranges]
    try:
        return _schedule(service.replace_weekly_hours(db, doctor_id, ranges))
    except service.DoctorNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found") from None
