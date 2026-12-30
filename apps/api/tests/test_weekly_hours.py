"""CLIN-7: doctors' weekly hours, and booking that honours them."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from typing import Any

import pytest
from conftest import MONDAY, Desk, FakeClock, clinic
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import issue_token
from clinicflow_api.seed import OPENING_HOURS

pytestmark = pytest.mark.db

type Range = tuple[int, str, str]
SPLIT_MONDAY: list[Range] = [(0, "08:00", "12:00"), (0, "13:00", "17:00")]


@pytest.fixture
def as_staff(clock: FakeClock) -> Callable[[int, Role], dict[str, str]]:
    """The Authorization header of a staff user."""

    def header(staff_id: int, role: Role) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {issue_token(StaffUser(id=staff_id, role=role), clock())}"
        }

    return header


type AsStaff = Callable[[int, Role], dict[str, str]]


def save(desk: Desk, header: dict[str, str], doctor_id: int, *ranges: Any) -> Any:
    keys = ("weekday", "start_time", "end_time")
    body = {"ranges": [dict(zip(keys, r, strict=True)) for r in ranges]}
    return desk.api.put(f"/doctors/{doctor_id}/weekly-hours", headers=header, json=body)


def read(desk: Desk, header: dict[str, str], doctor_id: int) -> Any:
    return desk.api.get(f"/doctors/{doctor_id}/weekly-hours", headers=header)


def week(res: Any) -> list[Range]:
    assert res.status_code == 200, res.text
    return [(r["weekday"], r["start_time"][:5], r["end_time"][:5]) for r in res.json()["ranges"]]


OPENING = [(day, f"{start:%H:%M}", f"{end:%H:%M}") for day, start, end in OPENING_HOURS]


def test_req_01_a_doctor_saves_their_own_week(desk: Desk, as_staff: AsStaff) -> None:
    me = as_staff(desk.rahman, Role.DOCTOR)
    assert week(read(desk, me, desk.rahman)) == OPENING
    assert week(save(desk, me, desk.rahman, *reversed(SPLIT_MONDAY))) == SPLIT_MONDAY
    assert week(read(desk, me, desk.rahman)) == SPLIT_MONDAY
    assert week(save(desk, me, desk.rahman, (6, "10:00", "11:30"))) == [(6, "10:00", "11:30")]
    assert week(save(desk, me, desk.rahman)) == []
    colleague = as_staff(desk.becker, Role.DOCTOR)
    assert week(read(desk, colleague, desk.becker)) == OPENING


def test_req_02_and_inv_5_only_the_doctor_and_an_admin(desk: Desk, as_staff: AsStaff) -> None:
    colleague = as_staff(desk.becker, Role.DOCTOR)
    receptionist = as_staff(desk.actor_id, Role.RECEPTIONIST)
    for header in (colleague, receptionist):
        assert read(desk, header, desk.rahman).status_code == 403
        assert save(desk, header, desk.rahman, *SPLIT_MONDAY).status_code == 403
    assert save(desk, receptionist, desk.actor_id, *SPLIT_MONDAY).status_code == 403
    assert week(read(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman)) == OPENING


def test_req_03_an_admin_covers_for_any_active_doctor(
    desk: Desk, as_staff: AsStaff, make_staff: Callable[..., StaffUser], db_session: Session
) -> None:
    admin = as_staff(make_staff(Role.ADMIN).id, Role.ADMIN)
    assert week(save(desk, admin, desk.becker, *SPLIT_MONDAY)) == SPLIT_MONDAY
    assert week(read(desk, admin, desk.becker)) == SPLIT_MONDAY

    db_session.get_one(StaffUser, desk.becker).disabled = True
    db_session.commit()
    for not_a_doctor in (desk.becker, desk.actor_id, 2**31 - 1):
        assert read(desk, admin, not_a_doctor).status_code == 404
        res = save(desk, admin, not_a_doctor, *SPLIT_MONDAY)
        assert (res.status_code, res.json()) == (404, {"detail": "Doctor not found"})
    # Their token still works until it expires, but not for this.
    assert read(desk, as_staff(desk.becker, Role.DOCTOR), desk.becker).status_code == 404


@pytest.mark.parametrize(
    "ranges",
    [
        [(0, "12:00", "08:00")],
        [(0, "08:00", "08:00")],
        [(7, "08:00", "12:00")],
        [(-1, "08:00", "12:00")],
        [(0, "08:00:30", "12:00")],
        [(0, "08:00+01:00", "12:00+01:00")],
        [(0, "08:00", "24:00")],
        [(0, "", "12:00")],
        [(0, "08:00", "12:00"), (0, "11:00", "13:00")],
        [(0, "08:00", "17:00"), (0, "09:00", "10:00")],
        [(0, "12:00", "17:00"), (0, "08:00", "12:00")],  # they touch
        [(1, "08:00", "12:00"), (0, "12:00", "08:00")],  # one good, one bad
    ],
)
def test_req_04_and_inv_8_a_bad_week_keeps_the_old_one(
    desk: Desk, as_staff: AsStaff, ranges: list[Range]
) -> None:
    me = as_staff(desk.rahman, Role.DOCTOR)
    assert save(desk, me, desk.rahman, *ranges).status_code == 422
    assert week(read(desk, me, desk.rahman)) == OPENING


def outcome(res: Any) -> tuple[int, str | None]:
    return res.status_code, res.json().get("detail")


REFUSED = (409, "outside hours")
BOOKED = (201, None)


def test_req_05_and_06_a_visit_fits_inside_one_range(desk: Desk, as_staff: AsStaff) -> None:
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman, *SPLIT_MONDAY)
    for time, length, expected in (
        ("12:15", 15, REFUSED),
        ("11:45", 30, REFUSED),
        ("12:45", 30, REFUSED),
        ("11:45", 15, BOOKED),
        ("13:00", 30, BOOKED),
        ("10:00", 15, BOOKED),
    ):
        res = desk.book(starts_at=clinic(MONDAY, time), length_minutes=length)
        assert outcome(res) == expected, time


def test_req_05_each_doctor_has_their_own_hours(desk: Desk, as_staff: AsStaff) -> None:
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman, (1, "08:00", "12:00"))
    assert outcome(desk.book()) == REFUSED
    booked = desk.book(doctor_id=desk.becker)
    assert outcome(booked) == BOOKED
    move = {"doctor_id": desk.rahman, "starts_at": clinic(MONDAY, "09:00"), "length_minutes": 15}
    path = f"/{booked.json()['id']}/reschedule"
    assert outcome(desk.post(path, move)) == REFUSED
    tuesday = move | {"starts_at": clinic("2026-01-06", "09:00")}
    assert desk.post(path, tuesday).status_code == 200


def test_req_06_a_doctor_without_hours_cannot_be_booked(desk: Desk, as_staff: AsStaff) -> None:
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman)
    assert outcome(desk.book()) == REFUSED


def test_a_change_of_hours_keeps_existing_appointments(
    desk: Desk, as_staff: AsStaff, db_session: Session
) -> None:
    id_ = desk.book().json()["id"]
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman)
    assert db_session.get_one(Appointment, id_).status == "booked"


@pytest.mark.parametrize(
    ("monday", "in_utc"),
    [
        ("2026-03-02", datetime(2026, 3, 2, 14, tzinfo=UTC)),
        ("2026-03-09", datetime(2026, 3, 9, 13, tzinfo=UTC)),  # clocks went forward
        ("2026-11-02", datetime(2026, 11, 2, 14, tzinfo=UTC)),  # and back
    ],
)
def test_req_05_hours_follow_the_clinics_clock(
    desk: Desk, as_staff: AsStaff, db_session: Session, monday: str, in_utc: datetime
) -> None:
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman, (0, "08:00", "17:00"))
    res = desk.book(starts_at=clinic(monday, "08:00"))
    assert outcome(res) == BOOKED
    assert db_session.get_one(Appointment, res.json()["id"]).starts_at == in_utc
    assert outcome(desk.book(starts_at=clinic(monday, "07:45"))) == REFUSED


def test_req_06_start_after_hours_while_the_clocks_go_back(desk: Desk, as_staff: AsStaff) -> None:
    save(desk, as_staff(desk.rahman, Role.DOCTOR), desk.rahman, (6, "00:00", "01:00"))
    # 01:45 to 02:00 summer time, which is 01:00 winter time.
    assert outcome(desk.book(starts_at=clinic("2026-11-01", "01:45"))) == REFUSED
    assert outcome(desk.book(starts_at=clinic("2026-11-01", "00:45"))) == BOOKED


def test_req_01_two_saves_at_once_never_mix(committed_desk: Desk, as_staff: AsStaff) -> None:
    desk = committed_desk
    me = as_staff(desk.rahman, Role.DOCTOR)
    with ThreadPoolExecutor(2) as pool:
        for _ in range(20):
            barrier = Barrier(2)

            def request(ranges: list[Range], barrier: Barrier = barrier) -> int:
                barrier.wait()
                status: int = save(desk, me, desk.rahman, *ranges).status_code
                return status

            assert list(pool.map(request, (SPLIT_MONDAY, OPENING))) == [200, 200]
            assert week(read(desk, me, desk.rahman)) in (SPLIT_MONDAY, OPENING)
