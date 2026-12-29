from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from clinicflow_api.appointments import service
from clinicflow_api.appointments.models import Appointment
from clinicflow_api.appointments.schemas import AppointmentResponse, BookAppointmentRequest
from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db

require_front_desk = require_roles(Role.RECEPTIONIST, Role.ADMIN)
router = APIRouter(
    prefix="/appointments", tags=["appointments"], dependencies=[Depends(require_front_desk)]
)


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(
    body: BookAppointmentRequest,
    current: Annotated[CurrentStaff, Depends(require_front_desk)],
    db: Annotated[Session, Depends(get_db)],
    clock: ClockDep,
) -> Appointment:
    try:
        return service.book(
            db,
            patient_id=body.patient_id,
            doctor_id=body.doctor_id,
            starts_at=body.starts_at,
            length_minutes=body.length_minutes,
            by=current,
            now=clock(),
        )
    except service.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None
    except service.RefusedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
