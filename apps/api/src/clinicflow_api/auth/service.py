"""Password hashing, login tokens and staff lookups."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache

import bcrypt
import jwt
from psycopg.errors import UniqueViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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


class EmailTakenError(Exception):
    """Another account, active or disabled, already uses this email."""


class DisabledAdminError(Exception):
    """The caller's account was disabled after their token was issued."""


class OwnAccountError(Exception):
    """Nobody may disable themselves: there is no way to enable an account again."""


class StaffNotFoundError(Exception):
    pass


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


def list_doctors(db: Session) -> list[StaffUser]:
    """The doctors who can be booked."""
    return list(
        db.scalars(
            select(StaffUser)
            .where(StaffUser.role == Role.DOCTOR, StaffUser.disabled.is_(False))
            .order_by(StaffUser.name, StaffUser.id)
        )
    )


def lock_doctors(db: Session, ids: set[int]) -> set[int]:
    """Hold these doctors until the transaction ends. Returns those who can be booked."""
    query = (
        select(StaffUser.id, StaffUser.disabled)
        .where(StaffUser.id.in_(ids), StaffUser.role == Role.DOCTOR)
        .order_by(StaffUser.id)  # always the same order, so two requests cannot deadlock
        .with_for_update(key_share=True)
    )
    return {staff_id for staff_id, disabled in db.execute(query) if not disabled}


def staff_names(db: Session, ids: Iterable[int]) -> dict[int, str]:
    """Names by id, disabled accounts included."""
    query = select(StaffUser).where(StaffUser.id.in_(ids))
    return {staff.id: staff.name for staff in db.scalars(query)}


def list_staff(db: Session) -> list[StaffUser]:
    return list(db.scalars(select(StaffUser).order_by(StaffUser.name, StaffUser.id)))


def _require_active_admin(db: Session, admin: CurrentStaff) -> None:
    """Refuse a disabled ADMIN whose token has not expired yet.

    Other routes trust the token, but account changes outlast it. Locking every active ADMIN makes
    two ADMINs who disable each other take turns, so one of them always stays active.
    """
    active_ids = db.scalars(
        select(StaffUser.id)
        .where(StaffUser.role == Role.ADMIN, StaffUser.disabled.is_(False))
        .order_by(StaffUser.id)
        .with_for_update(key_share=True)  # leaves the ids usable by new audit entries
    ).all()
    if admin.id not in active_ids:
        raise DisabledAdminError


def create_staff(
    db: Session, *, name: str, email: str, role: Role, password: str, by: CurrentStaff
) -> StaffUser:
    _require_active_admin(db, by)
    staff = StaffUser(name=name, email=email, role=role, password_hash=hash_password(password))
    db.add(staff)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # The constraint is the check, so two simultaneous requests cannot both pass.
        if isinstance(exc.orig, UniqueViolation):
            raise EmailTakenError from None
        raise
    return staff


def disable_staff(db: Session, staff_id: int, *, by: CurrentStaff) -> StaffUser:
    _require_active_admin(db, by)
    if staff_id == by.id:
        raise OwnAccountError
    staff = db.get(StaffUser, staff_id)
    if staff is None:
        raise StaffNotFoundError
    staff.disabled = True
    db.commit()
    return staff
