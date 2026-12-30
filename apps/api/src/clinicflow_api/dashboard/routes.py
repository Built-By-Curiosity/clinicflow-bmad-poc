from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from clinicflow_api.appointments.schemas import ClinicDate
from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff
from clinicflow_api.core.clinic_time import clinic_today
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.dashboard import service
from clinicflow_api.dashboard.schemas import (
    DailyCounts,
    DoctorDay,
    DoctorDayItem,
    DoctorFreeSlots,
    FreeSlots,
)
from clinicflow_api.db import get_db

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
require_front_desk = require_roles(Role.RECEPTIONIST, Role.ADMIN)
require_admin = require_roles(Role.ADMIN)
require_doctor = require_roles(Role.DOCTOR)


def _day_or_today(
    clock: ClockDep,
    day: Annotated[
        ClinicDate | None,
        Query(alias="date", description="A date in clinic time; the clinic's today when left out"),
    ] = None,
) -> date:
    return day or clinic_today(clock())


Day = Annotated[date, Depends(_day_or_today)]
Db = Annotated[Session, Depends(get_db)]


@router.get("/free-slots", response_model=FreeSlots, dependencies=[Depends(require_front_desk)])
def read_free_slots(day: Day, db: Db, clock: ClockDep) -> FreeSlots:
    return FreeSlots(
        date=day,
        doctors=[
            DoctorFreeSlots(doctor_id=doctor.id, doctor_name=doctor.name, starts=starts)
            for doctor, starts in service.free_slots(db, day, clock())
        ],
    )


@router.get("/counts", response_model=DailyCounts, dependencies=[Depends(require_admin)])
def read_daily_counts(day: Day, db: Db) -> DailyCounts:
    return service.daily_counts(db, day)


@router.get("/doctors/{doctor_id}", response_model=DoctorDay)
def read_doctor_day(
    doctor_id: Annotated[int, Path(ge=1, le=2**31 - 1)],
    current: Annotated[CurrentStaff, Depends(require_doctor)],
    day: Day,
    db: Db,
) -> DoctorDay:
    if current.id != doctor_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only open your own day")
    return DoctorDay(
        date=day,
        appointments=[
            DoctorDayItem(
                id=appointment.id,
                starts_at=appointment.starts_at,
                length_minutes=appointment.length_minutes,
                patient_name=patient_name,
                reason_for_visit=reason,
            )
            for appointment, patient_name, reason in service.doctor_day(db, doctor_id, day)
        ],
    )
