from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from clinicflow_api.appointments import service
from clinicflow_api.appointments.models import Appointment
from clinicflow_api.appointments.schemas import (
    AppointmentListItem,
    AppointmentResponse,
    BookAppointmentRequest,
    CancelRequest,
    ClinicDate,
    RescheduleRequest,
)
from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db

require_front_desk = require_roles(Role.RECEPTIONIST, Role.ADMIN)
router = APIRouter(
    prefix="/appointments", tags=["appointments"], dependencies=[Depends(require_front_desk)]
)


# The id column is a 32-bit integer; a larger number would fail in the query.
AppointmentId = Annotated[int, Path(ge=1, le=2**31 - 1)]
FrontDesk = Annotated[CurrentStaff, Depends(require_front_desk)]
Db = Annotated[Session, Depends(get_db)]


@contextmanager
def _refusals_as_http_errors() -> Iterator[None]:
    try:
        yield
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None
    except service.RefusedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None


@router.get("", response_model=list[AppointmentListItem])
def list_appointments(
    day: Annotated[ClinicDate, Query(alias="date", description="A date in clinic time")], db: Db
) -> list[AppointmentListItem]:
    return [
        AppointmentListItem(
            **AppointmentResponse.model_validate(appointment).model_dump(),
            patient_name=patient_name,
            doctor_name=doctor_name,
        )
        for appointment, patient_name, doctor_name in service.list_day(db, day)
    ]


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(
    body: BookAppointmentRequest, current: FrontDesk, db: Db, clock: ClockDep
) -> Appointment:
    with _refusals_as_http_errors():
        return service.book(
            db,
            patient_id=body.patient_id,
            doctor_id=body.doctor_id,
            starts_at=body.starts_at,
            length_minutes=body.length_minutes,
            by=current,
            now=clock(),
        )


@router.post("/{appointment_id}/reschedule", response_model=AppointmentResponse)
def reschedule_appointment(
    appointment_id: AppointmentId,
    body: RescheduleRequest,
    current: FrontDesk,
    db: Db,
    clock: ClockDep,
) -> Appointment:
    with _refusals_as_http_errors():
        return service.reschedule(
            db,
            appointment_id,
            doctor_id=body.doctor_id,
            starts_at=body.starts_at,
            length_minutes=body.length_minutes,
            by=current,
            now=clock(),
        )


@router.post("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: AppointmentId,
    body: CancelRequest,
    current: FrontDesk,
    db: Db,
    clock: ClockDep,
) -> Appointment:
    with _refusals_as_http_errors():
        return service.cancel(db, appointment_id, reason=body.reason, by=current, now=clock())
