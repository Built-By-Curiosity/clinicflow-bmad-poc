from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from clinicflow_api.auth import service
from clinicflow_api.auth.dependencies import not_logged_in, require_roles
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.schemas import (
    CreateStaffRequest,
    DoctorListItem,
    LoggedInStaff,
    LoginRequest,
    LoginResponse,
    StaffListItem,
)
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db

login_router = APIRouter(prefix="/auth", tags=["auth"])
require_admin = require_roles(Role.ADMIN)
staff_router = APIRouter(prefix="/staff", tags=["staff"], dependencies=[Depends(require_admin)])

doctors_router = APIRouter(
    prefix="/doctors",
    tags=["staff"],
    dependencies=[Depends(require_roles(Role.RECEPTIONIST, Role.ADMIN))],
)

# The id column is a 32-bit integer; a larger number would fail in the query.
StaffId = Annotated[int, Path(ge=1, le=2**31 - 1)]


@login_router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest, db: Annotated[Session, Depends(get_db)], clock: ClockDep
) -> LoginResponse:
    try:
        staff, token = service.log_in(db, body.email, body.password, clock())
    except service.InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password") from None
    return LoginResponse(access_token=token, staff=LoggedInStaff.model_validate(staff))


@doctors_router.get("", response_model=list[DoctorListItem])
def list_doctors(db: Annotated[Session, Depends(get_db)]) -> list[StaffUser]:
    return service.list_doctors(db)


@staff_router.get("", response_model=list[StaffListItem])
def list_staff(db: Annotated[Session, Depends(get_db)]) -> list[StaffUser]:
    return service.list_staff(db)


@staff_router.post("", response_model=StaffListItem, status_code=status.HTTP_201_CREATED)
def create_staff(
    body: CreateStaffRequest,
    current: Annotated[service.CurrentStaff, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> StaffUser:
    try:
        return service.create_staff(
            db,
            name=body.name,
            email=body.email,
            role=body.role,
            password=body.password,
            by=current,
        )
    except service.DisabledAdminError:
        raise not_logged_in() from None
    except service.EmailTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already used") from None


@staff_router.post("/{staff_id}/disable", response_model=StaffListItem)
def disable_staff(
    staff_id: StaffId,
    current: Annotated[service.CurrentStaff, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> StaffUser:
    try:
        return service.disable_staff(db, staff_id, by=current)
    except service.DisabledAdminError:
        raise not_logged_in() from None
    except service.OwnAccountError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot disable your own account"
        ) from None
    except service.StaffNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Staff account not found") from None
