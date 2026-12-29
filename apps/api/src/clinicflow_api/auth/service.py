"""Password hashing, login tokens and staff lookups."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.core.config import get_settings

TOKEN_LIFETIME = timedelta(hours=8)
_ALGORITHM = "HS256"
BCRYPT_MAX_BYTES = 72


class InvalidCredentialsError(Exception):
    """Wrong email, wrong password or disabled account; callers must not say which."""


class InvalidTokenError(Exception):
    """The token is malformed, not signed by us, or expired."""


@dataclass(frozen=True)
class CurrentStaff:
    """Who is calling, as stated by their token."""

    id: int
    role: Role


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode("ascii")


def _password_matches(password: str, password_hash: str) -> bool:
    raw = password.encode()
    # bcrypt raises above 72 bytes. No stored password can be that long, so it is just wrong.
    return len(raw) <= BCRYPT_MAX_BYTES and bcrypt.checkpw(raw, password_hash.encode("ascii"))


@lru_cache
def _unknown_email_hash() -> str:
    return hash_password("no account has this password")


def log_in(db: Session, email: str, password: str, now: datetime) -> tuple[StaffUser, str]:
    """The staff user and their new token."""
    staff = db.scalar(select(StaffUser).where(StaffUser.email == email))
    # Always check a hash, so response time does not reveal which emails exist.
    stored_hash = staff.password_hash if staff else _unknown_email_hash()
    matches = _password_matches(password, stored_hash)
    if staff is None or not matches or staff.disabled:
        raise InvalidCredentialsError
    return staff, issue_token(staff, now)


def issue_token(staff: StaffUser, now: datetime) -> str:
    claims = {
        "sub": str(staff.id),
        "role": staff.role.value,
        "iat": now,
        "exp": now + TOKEN_LIFETIME,
    }
    return jwt.encode(claims, get_settings().jwt_secret, algorithm=_ALGORITHM)


def read_token(token: str, now: datetime) -> CurrentStaff:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_ALGORITHM],
            # PyJWT compares times with the system clock; expiry is checked below with ours.
            options={
                "require": ["sub", "role", "exp"],
                "verify_exp": False,
                "verify_iat": False,
            },
        )
        expires_at = int(claims["exp"])
        staff = CurrentStaff(id=int(claims["sub"]), role=Role(claims["role"]))
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise InvalidTokenError from exc
    if now.timestamp() >= expires_at:
        raise InvalidTokenError
    return staff


def list_staff(db: Session) -> list[StaffUser]:
    return list(db.scalars(select(StaffUser).order_by(StaffUser.name, StaffUser.id)))
