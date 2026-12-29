from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from clinicflow_api.auth import service
from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.schemas import (
    LoggedInStaff,
    LoginRequest,
    LoginResponse,
    StaffListItem,
)
from clinicflow_api.core.clock import ClockDep
from clinicflow_api.db import get_db

login_router = APIRouter(prefix="/auth", tags=["auth"])
staff_router = APIRouter(
    prefix="/staff", tags=["staff"], dependencies=[Depends(require_roles(Role.ADMIN))]
)


@login_router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest, db: Annotated[Session, Depends(get_db)], clock: ClockDep
) -> LoginResponse:
    try:
        staff, token = service.log_in(db, body.email, body.password, clock())
    except service.InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password") from None
    return LoginResponse(access_token=token, staff=LoggedInStaff.model_validate(staff))


@staff_router.get("", response_model=list[StaffListItem])
def list_staff(db: Annotated[Session, Depends(get_db)]) -> list[StaffUser]:
    return service.list_staff(db)
