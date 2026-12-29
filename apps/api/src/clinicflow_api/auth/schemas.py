from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from clinicflow_api.auth.models import Role


class LoginRequest(BaseModel):
    # PostgreSQL text cannot hold NUL, so it is refused here instead of failing in the query.
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_lower=True,
            min_length=1,
            max_length=254,
            pattern=r"^[^\x00]+$",
        ),
    ]
    # No upper limit: a password that is too long is simply wrong (401).
    password: str = Field(min_length=1)


class LoggedInStaff(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: Role


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - the scheme name, not a secret
    staff: LoggedInStaff


class StaffListItem(BaseModel):
    """One row of the ADMIN staff list. Never add the password hash here."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: Role
    disabled: bool
