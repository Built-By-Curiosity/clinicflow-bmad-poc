from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.db import get_db
from clinicflow_api.patients import service
from clinicflow_api.patients.models import Patient
from clinicflow_api.patients.schemas import PatientListItem

router = APIRouter(
    prefix="/patients",
    tags=["patients"],
    dependencies=[Depends(require_roles(Role.RECEPTIONIST, Role.ADMIN))],
)


@router.get("", response_model=list[PatientListItem])
def list_patients(db: Annotated[Session, Depends(get_db)]) -> list[Patient]:
    return service.list_patients(db)
