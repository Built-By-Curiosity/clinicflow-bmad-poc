from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import BCRYPT_MAX_BYTES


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


class DoctorListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class StaffListItem(BaseModel):
    """One row of the ADMIN staff list. Never add the password hash here."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: Role
    disabled: bool


def _fits_bcrypt(password: str) -> str:
    if len(password.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes")
    return password


class CreateStaffRequest(BaseModel):
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$"
        ),
    ]
    # name@domain.tld in ASCII, with the characters a browser's email field accepts. Python and
    # PostgreSQL lower-case only ASCII the same way, and the table requires lower case.
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_lower=True,
            max_length=254,
            pattern=r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$",
        ),
    ]
    role: Role
    password: Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]
