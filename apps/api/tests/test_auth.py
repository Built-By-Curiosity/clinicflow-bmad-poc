import json
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import jwt
import pytest
from conftest import STAFF_PASSWORD, FakeClock
from fastapi.testclient import TestClient

from clinicflow_api.auth.dependencies import require_roles
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.core.config import get_settings

pytestmark = pytest.mark.db

MakeStaff = Callable[..., StaffUser]
AuthHeader = Callable[[Role], dict[str, str]]


def log_in(api: TestClient, email: str, password: str = STAFF_PASSWORD) -> Any:
    return api.post("/auth/login", json={"email": email, "password": password})


def staff_status(api: TestClient, token: str) -> int:
    return api.get("/staff", headers={"Authorization": f"Bearer {token}"}).status_code


def claims(clock: FakeClock, **changes: Any) -> dict[str, Any]:
    """Claims that would be accepted, unless changed."""
    exp: datetime = clock() + timedelta(hours=1)
    return {"sub": "1", "role": "ADMIN", "exp": exp} | changes


def test_req_01_login_returns_token_with_id_and_role(
    api: TestClient, make_staff: MakeStaff
) -> None:
    staff = make_staff(Role.RECEPTIONIST)
    res = log_in(api, staff.email)
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"  # noqa: S105 - the scheme name
    assert body["staff"] == {"id": staff.id, "name": staff.name, "role": "RECEPTIONIST"}
    token = jwt.decode(
        body["access_token"],
        get_settings().jwt_secret,
        algorithms=["HS256"],
        options={"verify_exp": False, "verify_iat": False},
    )
    assert (token["sub"], token["role"]) == (str(staff.id), "RECEPTIONIST")


def test_login_ignores_email_case_and_outer_spaces(api: TestClient, make_staff: MakeStaff) -> None:
    staff = make_staff(Role.DOCTOR)
    assert log_in(api, f" {staff.email.upper()} ").status_code == 200


def test_req_02_token_expires_8_hours_after_login(
    api: TestClient, make_staff: MakeStaff, clock: FakeClock
) -> None:
    token = log_in(api, make_staff(Role.ADMIN).email).json()["access_token"]
    issued_at = clock()
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["exp"] == int((issued_at + timedelta(hours=8)).timestamp())

    clock.advance(timedelta(hours=8, seconds=-1))
    assert staff_status(api, token) == 200
    clock.advance(timedelta(seconds=1))
    assert staff_status(api, token) == 401
    clock.advance(timedelta(seconds=1))
    assert staff_status(api, token) == 401


def test_req_03_and_04_refused_logins_look_the_same(api: TestClient, make_staff: MakeStaff) -> None:
    active = make_staff(Role.RECEPTIONIST)
    disabled = make_staff(Role.DOCTOR, disabled=True)
    refused = [
        log_in(api, active.email, "wrong"),
        log_in(api, active.email, STAFF_PASSWORD + "x" * 100),  # above bcrypt's 72 bytes
        log_in(api, active.email, "x" * 5000),
        log_in(api, active.email, "\x00"),
        log_in(api, "nobody@test.example.com"),
        log_in(api, disabled.email),
    ]
    assert [r.status_code for r in refused] == [401] * len(refused)
    assert {r.text for r in refused} == {'{"detail":"Wrong email or password"}'}


@pytest.mark.parametrize(
    "body", [{}, {"email": "", "password": "x"}, {"email": "a\x00", "password": "x"}]
)
def test_invalid_login_body_is_422(api: TestClient, body: dict[str, str]) -> None:
    assert api.post("/auth/login", json=body).status_code == 422


@pytest.mark.parametrize(
    "header", [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}]
)
def test_inv_4_missing_token_is_401(api: TestClient, header: dict[str, str]) -> None:
    res = api.get("/staff", headers=header)
    assert res.status_code == 401
    assert res.headers["WWW-Authenticate"] == "Bearer"


def test_inv_4_forged_tokens_are_401(api: TestClient, clock: FakeClock) -> None:
    secret = get_settings().jwt_secret
    good = jwt.encode(claims(clock), secret, algorithm="HS256")
    assert staff_status(api, good) == 200  # the claims themselves are fine

    header, payload, signature = good.split(".")
    other_payload = jwt.encode(claims(clock, sub="2"), secret, algorithm="HS256").split(".")[1]
    assert other_payload != payload
    no_exp = claims(clock)
    del no_exp["exp"]
    forged = {
        "tampered": f"{header}.{other_payload}.{signature}",
        "other secret": jwt.encode(claims(clock), "another-secret-" * 3, algorithm="HS256"),
        "alg none": jwt.encode(claims(clock), None, algorithm="none"),
        "other algorithm": jwt.encode(claims(clock), secret, algorithm="HS512"),
        "no exp": jwt.encode(no_exp, secret, algorithm="HS256"),
        "unknown role": jwt.encode(claims(clock, role="OWNER"), secret, algorithm="HS256"),
        "bad id": jwt.encode(claims(clock, sub="x"), secret, algorithm="HS256"),
        "garbage": "not-a-token",
    }
    assert {name: staff_status(api, t) for name, t in forged.items()} == dict.fromkeys(forged, 401)


@pytest.mark.parametrize("role", [Role.DOCTOR, Role.RECEPTIONIST])
def test_inv_5_wrong_role_is_403(api: TestClient, auth_header: AuthHeader, role: Role) -> None:
    assert api.get("/staff", headers=auth_header(role)).status_code == 403


def test_admin_lists_staff_without_password_hashes(
    api: TestClient, auth_header: AuthHeader, make_staff: MakeStaff
) -> None:
    disabled = make_staff(Role.DOCTOR, disabled=True)
    res = api.get("/staff", headers=auth_header(Role.ADMIN))
    assert res.status_code == 200
    assert {
        "id": disabled.id,
        "name": disabled.name,
        "email": disabled.email,
        "role": "DOCTOR",
        "disabled": True,
    } in res.json()
    assert "hash" not in res.text and "$2" not in res.text


def test_require_roles_needs_a_role() -> None:
    with pytest.raises(ValueError, match="at least one role"):
        require_roles()


@pytest.mark.parametrize("field", ["email", "password"])
def test_invalid_unicode_is_422_and_the_input_is_not_sent_back(api: TestClient, field: str) -> None:
    body = {"email": "a@b.example.com", "password": "synthetic", field: "typed-value\ud800"}
    headers = {"Content-Type": "application/json"}
    res = api.post("/auth/login", content=json.dumps(body), headers=headers)
    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", field]
    assert "typed-value" not in res.text
