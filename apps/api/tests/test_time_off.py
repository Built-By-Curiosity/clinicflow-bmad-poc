"""CLIN-8: time off, and the booked appointments that no longer fit."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from typing import Any

import pytest
from conftest import MONDAY, NINE, AsStaff, Desk, FakeClock, clinic, rows
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment, AuditEntry
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.availability.models import TimeOff

pytestmark = pytest.mark.db

TUESDAY = "2026-01-06"
ALL_TUESDAY = (clinic(TUESDAY, "08:00"), clinic(TUESDAY, "17:00"))
REFUSED = (409, "outside availability")


def add(desk: Desk, header: dict[str, str], doctor_id: int, start: Any, end: Any) -> Any:
    def wire(value: Any) -> Any:
        return value.isoformat() if isinstance(value, datetime) else value

    body = {"starts_at": wire(start), "ends_at": wire(end)}
    return desk.api.post(f"/doctors/{doctor_id}/time-off", headers=header, json=body)


def blocks(desk: Desk, header: dict[str, str], doctor_id: int) -> Any:
    return desk.api.get(f"/doctors/{doctor_id}/time-off", headers=header)


def remove(desk: Desk, header: dict[str, str], doctor_id: int, id_: int) -> Any:
    return desk.api.delete(f"/doctors/{doctor_id}/time-off/{id_}", headers=header)


def affected(desk: Desk, header: dict[str, str] | None = None, **params: int) -> list[int]:
    path = "/appointments/outside-availability"
    res = desk.api.get(path, headers=header or desk.header, params=params)
    assert res.status_code == 200, res.text
    return [a["id"] for a in res.json()]


def outcome(res: Any) -> tuple[int, str | None]:
    return res.status_code, res.json().get("detail")


@pytest.fixture
def me(desk: Desk, as_staff: AsStaff) -> dict[str, str]:
    """Dr. Rahman."""
    return as_staff(desk.rahman, Role.DOCTOR)


@pytest.fixture
def admin(make_staff: Callable[..., StaffUser], as_staff: AsStaff) -> dict[str, str]:
    return as_staff(make_staff(Role.ADMIN).id, Role.ADMIN)


def test_req_08_doctor_and_admin_add_time_off_in_time_order(
    desk: Desk, me: dict[str, str], admin: dict[str, str]
) -> None:
    tuesday = add(desk, admin, desk.rahman, *ALL_TUESDAY)
    today = add(desk, me, desk.rahman, clinic(MONDAY, "07:00"), clinic(MONDAY, "10:30"))
    assert (tuesday.status_code, today.status_code) == (201, 201)
    listed = blocks(desk, me, desk.rahman).json()
    assert listed == [today.json(), tuesday.json()]
    assert datetime.fromisoformat(listed[1]["starts_at"]) == ALL_TUESDAY[0]
    assert datetime.fromisoformat(listed[1]["ends_at"]) == ALL_TUESDAY[1]
    assert blocks(desk, admin, desk.becker).json() == []


def test_req_08_a_removed_block_can_be_booked_again(
    desk: Desk, me: dict[str, str], admin: dict[str, str]
) -> None:
    id_ = add(desk, admin, desk.rahman, *ALL_TUESDAY).json()["id"]
    ten = clinic(TUESDAY, "10:00")
    assert outcome(desk.book(starts_at=ten)) == REFUSED
    not_theirs = remove(desk, admin, desk.becker, id_)
    assert outcome(not_theirs) == (404, "Time off not found")
    assert len(blocks(desk, me, desk.rahman).json()) == 1
    assert remove(desk, me, desk.rahman, id_).status_code == 204
    assert blocks(desk, me, desk.rahman).json() == []
    assert remove(desk, me, desk.rahman, id_).status_code == 404
    assert desk.book(starts_at=ten).status_code == 201


def test_req_08_and_inv_5_nobody_else(
    desk: Desk, me: dict[str, str], as_staff: AsStaff, db_session: Session
) -> None:
    id_ = add(desk, me, desk.rahman, *ALL_TUESDAY).json()["id"]
    for header in (as_staff(desk.becker, Role.DOCTOR), desk.header):
        assert blocks(desk, header, desk.rahman).status_code == 403
        assert add(desk, header, desk.rahman, *ALL_TUESDAY).status_code == 403
        assert remove(desk, header, desk.rahman, id_).status_code == 403
    assert rows(db_session, TimeOff) == 1


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (ALL_TUESDAY[1], ALL_TUESDAY[0]),
        (ALL_TUESDAY[0], ALL_TUESDAY[0]),
        ("2026-01-06T08:00:00", "2026-01-06T17:00:00"),
        ("2026-01-06T08:00:30Z", "2026-01-06T17:00:00Z"),
        ("0001-01-01T00:00:00+14:00", "2026-01-06T17:00:00Z"),
        ("", None),
    ],
)
def test_inv_8_bad_block(
    desk: Desk, me: dict[str, str], db_session: Session, start: Any, end: Any
) -> None:
    assert add(desk, me, desk.rahman, start, end).status_code == 422
    assert rows(db_session, TimeOff) == 0


def test_inv_8_not_an_active_doctor(desk: Desk, admin: dict[str, str], db_session: Session) -> None:
    db_session.get_one(StaffUser, desk.becker).disabled = True
    db_session.commit()
    for id_ in (desk.becker, desk.actor_id):
        assert outcome(add(desk, admin, id_, *ALL_TUESDAY)) == (404, "Doctor not found")
        assert blocks(desk, admin, id_).status_code == 404
        assert remove(desk, admin, id_, 1).status_code == 404
    assert rows(db_session, TimeOff) == 0


def test_inv_8_a_block_that_is_over(desk: Desk, me: dict[str, str], clock: FakeClock) -> None:
    start = clock() - timedelta(hours=2)
    assert outcome(add(desk, me, desk.rahman, start, clock())) == (409, "in the past")
    ends_soon = clock() + timedelta(minutes=1)
    assert add(desk, me, desk.rahman, start, ends_soon).status_code == 201
    clock.advance(timedelta(minutes=1))
    assert blocks(desk, me, desk.rahman).json() == []


def test_req_09_and_inv_3_only_a_visit_beside_the_block_is_booked(
    desk: Desk, me: dict[str, str]
) -> None:
    add(desk, me, desk.rahman, clinic(TUESDAY, "10:00"), clinic(TUESDAY, "11:00"))
    for time, length, expected in (
        ("09:45", 30, REFUSED),
        ("10:15", 15, REFUSED),
        ("10:45", 30, REFUSED),
        ("09:45", 15, (201, None)),
        ("11:00", 30, (201, None)),
    ):
        res = desk.book(starts_at=clinic(TUESDAY, time), length_minutes=length)
        assert outcome(res) == expected, time
    other = desk.book(
        starts_at=clinic(TUESDAY, "10:15"), doctor_id=desk.becker, patient_id=desk.patient_b
    )
    move = {"doctor_id": desk.rahman, "length_minutes": 15}
    path = f"/{other.json()['id']}/reschedule"
    assert outcome(desk.post(path, move | {"starts_at": clinic(TUESDAY, "10:15")})) == REFUSED
    sunday = clinic("2026-01-11", "10:00")
    assert outcome(desk.book(starts_at=sunday)) == (409, "outside hours")


def test_req_10_and_11_a_block_keeps_and_lists_existing_appointments(
    desk: Desk, me: dict[str, str], admin: dict[str, str], db_session: Session
) -> None:
    inside = desk.book(starts_at=clinic(TUESDAY, "09:00")).json()["id"]
    cancelled = desk.book(starts_at=clinic(TUESDAY, "11:00")).json()["id"]
    desk.post(f"/{cancelled}/cancel", {"reason": "caller is away"})
    desk.book()  # on Monday
    assert affected(desk) == []
    audited = rows(db_session, AuditEntry)

    add(desk, admin, desk.rahman, *ALL_TUESDAY)
    assert db_session.get_one(Appointment, inside).status == "booked"
    assert rows(db_session, AuditEntry) == audited
    path = "/appointments/outside-availability"
    [listed] = desk.api.get(path, headers=desk.header).json()
    assert (listed["id"], listed["patient_name"], listed["doctor_name"]) == (
        inside,
        "Odalys Fenwick",
        "Test Doctor",
    )
    assert datetime.fromisoformat(listed["starts_at"]) == clinic(TUESDAY, "09:00")
    assert affected(desk, me, doctor_id=desk.rahman) == [inside]
    assert affected(desk, admin, doctor_id=desk.becker) == []

    move = {"doctor_id": desk.becker, "starts_at": clinic(TUESDAY, "09:00"), "length_minutes": 15}
    assert desk.post(f"/{inside}/reschedule", move).status_code == 200
    assert affected(desk) == []


def test_req_11_shorter_hours_list_what_falls_outside(desk: Desk, me: dict[str, str]) -> None:
    early = desk.book(starts_at=clinic(TUESDAY, "09:00")).json()["id"]
    late = desk.book(starts_at=clinic(TUESDAY, "11:45"), length_minutes=30).json()["id"]

    def save(*ranges: tuple[str, str]) -> None:
        body = {"ranges": [{"weekday": 1, "start_time": s, "end_time": e} for s, e in ranges]}
        path = f"/doctors/{desk.rahman}/weekly-hours"
        assert desk.api.put(path, headers=me, json=body).status_code == 200

    save(("08:00", "12:00"))
    assert affected(desk) == [late]
    save()
    assert affected(desk) == [early, late]
    save(("09:00", "12:15"))
    assert affected(desk) == []


def test_req_11_a_started_appointment_is_not_listed(
    desk: Desk, me: dict[str, str], clock: FakeClock
) -> None:
    id_ = desk.book().json()["id"]
    add(desk, me, desk.rahman, clinic(MONDAY, "08:00"), clinic(MONDAY, "17:00"))
    clock.now = NINE - timedelta(seconds=1)
    assert affected(desk) == [id_]
    clock.now = NINE
    assert affected(desk) == []


def test_req_11_clock_changes_affect_nothing(desk: Desk) -> None:
    for monday in ("2026-03-09", "2026-11-02"):
        assert desk.book(starts_at=clinic(monday, "08:00")).status_code == 201
    assert affected(desk) == []


def test_req_11_and_inv_5_a_doctor_reads_only_their_own(desk: Desk, me: dict[str, str]) -> None:
    for params in ({}, {"doctor_id": desk.becker}):
        path = "/appointments/outside-availability"
        assert desk.api.get(path, headers=me, params=params).status_code == 403


def test_req_09_a_block_and_a_booking_at_once(committed_desk: Desk, as_staff: AsStaff) -> None:
    desk = committed_desk
    me = as_staff(desk.rahman, Role.DOCTOR)
    with ThreadPoolExecutor(2) as pool:
        for round_ in range(20):
            start = clinic(TUESDAY, "08:00") + timedelta(minutes=15 * round_)
            end = start + timedelta(minutes=15)
            barrier = Barrier(2)

            def book(start: datetime = start, barrier: Barrier = barrier) -> Any:
                barrier.wait()
                return desk.book(starts_at=start)

            def block(
                start: datetime = start, end: datetime = end, barrier: Barrier = barrier
            ) -> Any:
                barrier.wait()
                return add(desk, me, desk.rahman, start, end)

            booked, blocked = (f.result() for f in (pool.submit(book), pool.submit(block)))
            assert blocked.status_code == 201
            # Never lost: either refused, or on the list.
            if booked.status_code == 201:
                assert booked.json()["id"] in affected(desk, me, doctor_id=desk.rahman)
            else:
                assert outcome(booked) == REFUSED
