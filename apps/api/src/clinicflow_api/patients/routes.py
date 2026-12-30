from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.core.clinic_time import clinic_today
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db
from clinicflow_api.patients import service
from clinicflow_api.patients.models import Intake, Patient
from clinicflow_api.patients.schemas import (
    DuplicateWarning,
    PatientListItem,
    PatientSearch,
    RegisterPatientRequest,
)

router = APIRouter(
    prefix="/patients",
    tags=["patients"],
    dependencies=[Depends(require_roles(Role.RECEPTIONIST, Role.ADMIN))],
)
Db = Annotated[Session, Depends(get_db)]

PATIENT_FIELDS = {"first_name", "last_name", "date_of_birth", "phone", "email"}


# POST, because the server logs every URL and patient fields must stay out of the logs (AD-9).
@router.post("/search", response_model=list[PatientListItem])
def search_patients(body: PatientSearch, db: Db) -> list[Patient]:
    if body.phone is not None:
        return service.find_by_phone(db, body.phone)
    assert body.last_name is not None and body.date_of_birth is not None  # noqa: S101 - schema rule
    return service.find_by_name(db, body.last_name, body.date_of_birth)


@router.post(
    "",
    response_model=PatientListItem,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"model": DuplicateWarning}},
)
def register_patient(
    body: RegisterPatientRequest, db: Db, clock: ClockDep
) -> Patient | JSONResponse:
    if body.date_of_birth > clinic_today(clock()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date of birth is in the future")
    patient = Patient(**body.model_dump(include=PATIENT_FIELDS))
    intake = Intake(**body.model_dump(exclude=PATIENT_FIELDS | {"confirm_duplicate"}))
    try:
        return service.register(db, patient, intake, confirm_duplicate=body.confirm_duplicate)
    except service.PossibleDuplicateError as exc:
        matches = [PatientListItem.model_validate(p) for p in exc.matches]
        warning = DuplicateWarning(matches=matches).model_dump(mode="json")
        return JSONResponse(warning, status.HTTP_409_CONFLICT)
