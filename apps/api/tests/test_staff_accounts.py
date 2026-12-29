from collections.abc import Callable
from typing import Any

import pytest
from conftest import STAFF_PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser

pytestmark = pytest.mark.db

MakeStaff = Callable[..., StaffUser]
AuthHeader = Callable[[Role], dict[str, str]]

NEW = {
    "name": "Casey Lindqvist",
    "email": "casey.lindqvist@test.example.com",
    "role": "RECEPTIONIST",
    "password": "synthetic-new-password",
}


@pytest.fixture
def admin(auth_header: AuthHeader) -> dict[str, str]:
    return auth_header(Role.ADMIN)


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(StaffUser)) or 0


def log_in(api: TestClient, email: str, password: str) -> int:
    return api.post("/auth/login", json={"email": email, "password": password}).status_code


def test_req_09_and_inv_9_created_user_logs_in_and_has_a_bcrypt_hash(
    api: TestClient, admin: dict[str, str], db_session: Session
) -> None:
    res = api.post("/staff", headers=admin, json=NEW | {"email": f" {NEW['email'].upper()} "})
    assert res.status_code == 201
    staff = db_session.scalars(select(StaffUser).where(StaffUser.email == NEW["email"])).one()
    assert res.json() == {
        "id": staff.id,
        "name": NEW["name"],
        "email": NEW["email"],
        "role": "RECEPTIONIST",
        "disabled": False,
    }
    assert staff.password_hash.startswith("$2b$12$")
    assert log_in(api, NEW["email"], NEW["password"]) == 200


@pytest.mark.parametrize("password", ["a" * 8, "a" * 72])
def test_password_limits_are_accepted(
    api: TestClient, admin: dict[str, str], password: str
) -> None:
    assert api.post("/staff", headers=admin, json=NEW | {"password": password}).status_code == 201
    assert log_in(api, NEW["email"], password) == 200


@pytest.mark.parametrize(
    "change",
    [
        {"role": "NURSE"},
        {"email": "no-at-sign.example.com"},
        {"email": "two@@test.example.com"},
        {"email": "no-tld@example"},
        {"email": "a@b..com"},
        {"email": "a@..b"},
        {"email": "<a>@b,c.d"},
        {"email": "with space@test.example.com"},
        {"email": "İ@test.example.com"},
        {"email": "a" * 250 + "@b.co"},
        {"name": "   "},
        {"name": "a\x00b"},
        {"name": "a" * 201},
        {"password": ""},
        {"password": "a" * 7},
        {"password": "a" * 73},
        {"password": "é" * 37},  # 37 characters, 74 bytes
        {"password": None},
    ],
)
def test_inv_8_invalid_account_is_422_and_creates_nothing(
    api: TestClient, admin: dict[str, str], db_session: Session, change: dict[str, Any]
) -> None:
    before = count(db_session)
    assert api.post("/staff", headers=admin, json=NEW | change).status_code == 422
    assert count(db_session) == before


@pytest.mark.parametrize("disabled", [False, True])
def test_req_10_taken_email_is_409_and_creates_nothing(
    api: TestClient,
    admin: dict[str, str],
    make_staff: MakeStaff,
    db_session: Session,
    disabled: bool,
) -> None:
    taken = make_staff(Role.DOCTOR, disabled=disabled).email
    before = count(db_session)
    # The service has no pre-check: this 409 comes from the unique constraint, as in a race.
    res = api.post("/staff", headers=admin, json=NEW | {"email": taken.upper()})
    assert res.status_code == 409
    assert res.json() == {"detail": "Email already used"}
    assert count(db_session) == before


def test_req_11_disabled_user_cannot_log_in_and_disabling_again_is_fine(
    api: TestClient, admin: dict[str, str], make_staff: MakeStaff
) -> None:
    staff = make_staff(Role.RECEPTIONIST)
    assert log_in(api, staff.email, STAFF_PASSWORD) == 200
    for _ in range(2):
        res = api.post(f"/staff/{staff.id}/disable", headers=admin)
        assert res.status_code == 200
        assert res.json()["disabled"] is True
    assert log_in(api, staff.email, STAFF_PASSWORD) == 401


def test_req_11_admin_cannot_disable_their_own_account(
    api: TestClient, admin: dict[str, str], db_session: Session
) -> None:
    me = db_session.scalars(select(StaffUser).where(StaffUser.role == Role.ADMIN)).one()
    assert api.post(f"/staff/{me.id}/disable", headers=admin).status_code == 409
    db_session.refresh(me)
    assert me.disabled is False


@pytest.mark.parametrize(
    ("staff_id", "status"), [(2**31 - 1, 404), (2**31, 422), (0, 422), ("x", 422)]
)
def test_req_11_unknown_account_changes_nothing(
    api: TestClient, admin: dict[str, str], db_session: Session, staff_id: object, status: int
) -> None:
    before = count(db_session)
    assert api.post(f"/staff/{staff_id}/disable", headers=admin).status_code == status
    assert count(db_session) == before
    assert not db_session.scalars(select(StaffUser).where(StaffUser.disabled)).all()


def test_disabled_admin_with_a_live_token_cannot_change_accounts(
    api: TestClient, admin: dict[str, str], make_staff: MakeStaff, db_session: Session
) -> None:
    target = make_staff(Role.DOCTOR)
    me = db_session.scalars(select(StaffUser).where(StaffUser.role == Role.ADMIN)).one()
    me.disabled = True
    db_session.commit()
    before = count(db_session)

    assert api.post("/staff", headers=admin, json=NEW | {"role": "ADMIN"}).status_code == 401
    assert api.post(f"/staff/{target.id}/disable", headers=admin).status_code == 401
    db_session.refresh(target)
    assert (count(db_session), target.disabled) == (before, False)
    # Every other route still trusts the token until it expires (owner, Gate 4).
    assert api.get("/staff", headers=admin).status_code == 200


@pytest.mark.parametrize("role", [Role.DOCTOR, Role.RECEPTIONIST])
def test_req_12_and_inv_5_other_roles_are_403_and_change_nothing(
    api: TestClient,
    auth_header: AuthHeader,
    make_staff: MakeStaff,
    db_session: Session,
    role: Role,
) -> None:
    target = make_staff(Role.ADMIN)
    header = auth_header(role)
    before = count(db_session)
    assert api.post("/staff", headers=header, json=NEW).status_code == 403
    assert api.post(f"/staff/{target.id}/disable", headers=header).status_code == 403
    db_session.refresh(target)
    assert (count(db_session), target.disabled) == (before, False)
