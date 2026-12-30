from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from typing import Any

import pytest
from conftest import MONDAY, NINE, Desk, FakeClock, clinic, rows
from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment, AuditEntry
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import issue_token
from clinicflow_api.db import get_engine
from clinicflow_api.reminders import service as reminders

pytestmark = pytest.mark.db

UNKNOWN = 2**31 - 1


@pytest.fixture
def booked(desk: Desk) -> dict[str, Any]:
    """Patient A with Dr. Rahman, Monday 09:00 for 30 minutes."""
    res = desk.book(length_minutes=30)
    assert res.status_code == 201
    body: dict[str, Any] = res.json()
    return body


def move(desk: Desk, id_: int, **changes: Any) -> Any:
    """Keep Dr. Rahman, 09:00 and 30 minutes, unless changed."""
    body = {"doctor_id": desk.rahman, "starts_at": NINE, "length_minutes": 30} | changes
    return desk.post(f"/{id_}/reschedule", body)


def cancel(desk: Desk, id_: int, reason: str = "caller is away") -> Any:
    return desk.post(f"/{id_}/cancel", {"reason": reason})


def state(db: Session) -> list[tuple[Any, ...]]:
    """Every stored appointment and the number of audit entries."""
    db.expire_all()
    columns = Appointment.__table__.columns
    stored = db.execute(select(*columns).order_by(Appointment.id)).all()
    return [*(tuple(row) for row in stored), (rows(db, AuditEntry),)]


def test_req_14_and_15_move_into_its_own_old_slot(desk: Desk, booked: dict[str, Any]) -> None:
    res = move(desk, booked["id"], starts_at=clinic(MONDAY, "09:15"))
    assert res.status_code == 200
    assert res.json() == booked | {"starts_at": "2026-01-05T15:15:00Z"}


def test_req_14_change_doctor_and_length(desk: Desk, booked: dict[str, Any]) -> None:
    res = move(desk, booked["id"], doctor_id=desk.becker, length_minutes=15)
    assert res.status_code == 200
    assert res.json() == booked | {"doctor_id": desk.becker, "length_minutes": 15}
    # The old slot is free again.
    assert desk.book(patient_id=desk.patient_b).status_code == 201


def test_req_14_inv_1_and_2_clash_leaves_the_original(
    desk: Desk, booked: dict[str, Any], db_session: Session
) -> None:
    ten, eleven = clinic(MONDAY, "10:00"), clinic(MONDAY, "11:00")
    assert desk.book(patient_id=desk.patient_b, starts_at=ten).status_code == 201
    assert desk.book(doctor_id=desk.becker, starts_at=eleven).status_code == 201
    before = state(db_session)
    for start, reason in ((ten, "doctor busy"), (eleven, "patient busy")):
        res = move(desk, booked["id"], starts_at=start)
        assert (res.status_code, res.json()) == (409, {"detail": reason})
        assert state(db_session) == before


@pytest.mark.parametrize(
    ("change", "status", "reason"),
    [
        ({"starts_at": clinic("2026-01-11", "10:00")}, 409, "outside hours"),
        ({"starts_at": clinic(MONDAY, "16:45")}, 409, "outside hours"),
        ({"starts_at": clinic("2026-01-02", "10:00")}, 409, "in the past"),
        ({}, 409, "no change"),
        ({"starts_at": clinic(MONDAY, "09:10")}, 422, None),
        ({"length_minutes": 45}, 422, None),
        ({"doctor_id": UNKNOWN}, 404, "Doctor not found"),
    ],
)
def test_req_14_inv_3_and_8_refused_move_leaves_the_original(
    desk: Desk,
    booked: dict[str, Any],
    db_session: Session,
    change: dict[str, Any],
    status: int,
    reason: str | None,
) -> None:
    before = state(db_session)
    res = move(desk, booked["id"], **change)
    assert res.status_code == status
    if reason is not None:
        assert res.json() == {"detail": reason}
    assert state(db_session) == before


def test_disabled_doctor_keeps_no_new_time_but_can_be_replaced(
    desk: Desk, booked: dict[str, Any], db_session: Session
) -> None:
    rahman, becker = (db_session.get_one(StaffUser, id_) for id_ in (desk.rahman, desk.becker))
    becker.disabled = True
    db_session.commit()
    assert move(desk, booked["id"], doctor_id=desk.becker).status_code == 404
    becker.disabled, rahman.disabled = False, True
    db_session.commit()
    assert move(desk, booked["id"], starts_at=clinic(MONDAY, "10:00")).status_code == 404
    assert move(desk, booked["id"], doctor_id=desk.becker).status_code == 200


@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "  "}, {"reason": "a" * 501}])
def test_req_16_cancel_needs_a_reason(
    desk: Desk, booked: dict[str, Any], db_session: Session, body: dict[str, str]
) -> None:
    before = state(db_session)
    assert desk.post(f"/{booked['id']}/cancel", body).status_code == 422
    assert state(db_session) == before


def test_req_17_cancel_frees_the_slot(desk: Desk, booked: dict[str, Any]) -> None:
    res = cancel(desk, booked["id"], " caller is away ")
    assert res.status_code == 200
    cancelled = {"status": "cancelled", "cancel_reason": "caller is away", "cancelled_late": True}
    assert res.json() == booked | cancelled
    assert desk.book(patient_id=desk.patient_b).status_code == 201


def test_req_17_a_cancelled_appointment_cannot_change(
    desk: Desk, booked: dict[str, Any], db_session: Session
) -> None:
    assert cancel(desk, booked["id"]).status_code == 200
    before = state(db_session)
    ten = clinic(MONDAY, "10:00")
    for res in (cancel(desk, booked["id"], "again"), move(desk, booked["id"], starts_at=ten)):
        assert (res.status_code, res.json()) == (409, {"detail": "already cancelled"})
    assert state(db_session) == before


def test_a_started_appointment_cannot_change(
    desk: Desk, booked: dict[str, Any], db_session: Session, clock: FakeClock
) -> None:
    clock.now = NINE
    before = state(db_session)
    ten = clinic(MONDAY, "10:00")
    for res in (cancel(desk, booked["id"]), move(desk, booked["id"], starts_at=ten)):
        assert (res.status_code, res.json()) == (409, {"detail": "already started"})
    assert state(db_session) == before


@pytest.mark.parametrize(
    ("before_start", "late"),
    [
        (timedelta(hours=23, minutes=59), True),
        (timedelta(hours=24), False),
        (timedelta(hours=24, minutes=1), False),
    ],
)
def test_req_18_late_is_under_24_hours(
    desk: Desk, clock: FakeClock, before_start: timedelta, late: bool
) -> None:
    start = clinic("2026-01-07", "09:00")
    id_ = desk.book(starts_at=start).json()["id"]
    clock.now = start - before_start
    desk.header = token_for(desk, clock)
    assert cancel(desk, id_).json()["cancelled_late"] is late


def token_for(desk: Desk, clock: FakeClock) -> dict[str, str]:
    """A fresh login, for tests that move the clock past the 8-hour token."""
    staff = StaffUser(id=desk.actor_id, role=Role.RECEPTIONIST)
    return {"Authorization": f"Bearer {issue_token(staff, clock())}"}


def test_req_19_a_reschedule_is_never_late(
    desk: Desk, booked: dict[str, Any], clock: FakeClock
) -> None:
    assert NINE - clock() == timedelta(hours=1)
    res = move(desk, booked["id"], starts_at=clinic("2026-01-06", "09:00"))
    assert (res.status_code, res.json()["cancelled_late"]) == (200, False)


def test_req_08_and_inv_6_one_audit_entry_per_change(
    desk: Desk,
    booked: dict[str, Any],
    db_session: Session,
    clock: FakeClock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock.advance(timedelta(minutes=5))
    ten = clinic(MONDAY, "10:00")
    assert move(desk, booked["id"], doctor_id=desk.becker).status_code == 200
    assert move(desk, booked["id"], doctor_id=desk.becker, starts_at=ten).status_code == 200
    assert move(desk, booked["id"], starts_at=clinic("2026-01-11", "10:00")).status_code == 409
    assert cancel(desk, booked["id"], "private words").status_code == 200

    entries = db_session.scalars(select(AuditEntry).order_by(AuditEntry.id)).all()[1:]
    assert [(e.action, e.changed_fields) for e in entries] == [
        ("rescheduled", ["doctor_id"]),
        ("rescheduled", ["starts_at", "ends_at"]),
        ("cancelled", ["status", "cancel_reason", "cancelled_late"]),
    ]
    whose = {(e.actor_id, e.appointment_id, e.at) for e in entries}
    assert whose == {(desk.actor_id, booked["id"], clock())}
    assert "private words" not in caplog.text


def test_req_08_a_cancellation_in_time_does_not_list_the_late_flag(
    desk: Desk, db_session: Session
) -> None:
    id_ = desk.book(starts_at=clinic("2026-01-07", "09:00")).json()["id"]
    assert cancel(desk, id_).status_code == 200
    entry = db_session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc())).first()
    assert entry is not None
    assert entry.changed_fields == ["status", "cancel_reason"]


def test_req_09_and_10_reminders_follow_the_change(
    desk: Desk, booked: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, int]] = []
    for name in ("plan", "cancel"):

        def spy(_db: Session, id_: int, name: str = name) -> None:
            calls.append((name, id_))

        monkeypatch.setattr(reminders, f"{name}_for_appointment", spy)
    assert move(desk, booked["id"]).status_code == 409
    assert move(desk, booked["id"], starts_at=clinic(MONDAY, "10:00")).status_code == 200
    assert cancel(desk, booked["id"]).status_code == 200
    assert calls == [("plan", booked["id"]), ("cancel", booked["id"])]


def test_unknown_appointment_is_404(desk: Desk) -> None:
    for res in (cancel(desk, UNKNOWN), move(desk, UNKNOWN)):
        assert (res.status_code, res.json()) == (404, {"detail": "Appointment not found"})
    assert cancel(desk, 2**31).status_code == 422


def test_inv_5_doctor_role_is_403(
    desk: Desk, booked: dict[str, Any], db_session: Session, clock: FakeClock
) -> None:
    before = state(db_session)
    doctor = db_session.get_one(StaffUser, desk.rahman)
    desk.header = {"Authorization": f"Bearer {issue_token(doctor, clock())}"}
    assert cancel(desk, booked["id"]).status_code == 403
    assert move(desk, booked["id"], starts_at=clinic(MONDAY, "10:00")).status_code == 403
    params = {"date": MONDAY}
    assert desk.api.get("/appointments", headers=desk.header, params=params).status_code == 403
    assert state(db_session) == before


def test_req_20_list_one_clinic_date(desk: Desk, db_session: Session) -> None:
    def book(day: str, time: str, **who: int) -> int:
        id_: int = desk.book(starts_at=clinic(day, time), **who).json()["id"]
        return id_

    late = book("2026-01-06", "16:45")
    early = book("2026-01-06", "08:00", doctor_id=desk.becker, patient_id=desk.patient_b)
    book(MONDAY, "16:45")
    book("2026-01-07", "08:00")
    assert cancel(desk, early).status_code == 200
    db_session.get_one(StaffUser, desk.becker).disabled = True  # still named in the list
    db_session.commit()

    params = {"date": "2026-01-06"}
    listed = desk.api.get("/appointments", headers=desk.header, params=params).json()
    assert [(a["id"], a["patient_name"], a["doctor_name"]) for a in listed] == [
        (early, "Bram Castellan", "Test Becker"),
        (late, "Odalys Fenwick", "Test Doctor"),
    ]
    assert (listed[0]["status"], listed[0]["cancel_reason"]) == ("cancelled", "caller is away")
    assert [a["cancelled_late"] for a in listed] == [False, False]
    today = book(MONDAY, "10:00")
    assert cancel(desk, today).status_code == 200
    params = {"date": MONDAY}
    listed = desk.api.get("/appointments", headers=desk.header, params=params).json()
    assert [(a["id"], a["cancelled_late"]) for a in listed][0] == (today, True)


def test_req_20_a_clinic_date_is_not_a_utc_date(desk: Desk, db_session: Session) -> None:
    # Outside opening hours, so stored directly: 23:45 on Monday is already Tuesday in UTC.
    start = clinic(MONDAY, "23:45")
    ids = {"patient_id": desk.patient_a, "doctor_id": desk.rahman}
    end = start + timedelta(minutes=15)
    db_session.add(Appointment(starts_at=start, ends_at=end, status="booked", **ids))
    db_session.commit()
    for day, expected in ((MONDAY, 1), ("2026-01-06", 0)):
        res = desk.api.get("/appointments", headers=desk.header, params={"date": day})
        assert len(res.json()) == expected


@pytest.mark.parametrize("day", ["", "tomorrow", "2026-02-30", "9999-12-31"])
def test_bad_date_is_422(desk: Desk, day: str) -> None:
    res = desk.api.get("/appointments", headers=desk.header, params={"date": day})
    assert res.status_code == 422


def together(first: Callable[[], Any], second: Callable[[], Any]) -> list[tuple[int, str | None]]:
    """Send two requests at the same moment."""
    barrier = Barrier(2)

    def send(request: Callable[[], Any]) -> tuple[int, str | None]:
        barrier.wait()
        res = request()
        return res.status_code, res.json().get("detail")

    with ThreadPoolExecutor(2) as pool:
        return sorted(pool.map(send, (first, second)))


def slots(round_: int) -> tuple[datetime, datetime, datetime]:
    """Three neighbouring slots that no other round uses."""
    start = NINE + timedelta(days=round_ // 10, minutes=45 * (round_ % 10))
    return start, start + timedelta(minutes=15), start + timedelta(minutes=30)


def test_req_14_simultaneous_moves_never_clash(committed_desk: Desk) -> None:
    desk = committed_desk
    for round_ in range(20):
        one, two, free = slots(round_)
        a = desk.book(starts_at=one).json()["id"]
        b = desk.book(starts_at=two, patient_id=desk.patient_b).json()["id"]

        def to(id_: int, start: datetime) -> Callable[[], Any]:
            return lambda: move(desk, id_, starts_at=start, length_minutes=15)

        # Into each other's slot: both are still taken, so neither moves.
        assert together(to(a, two), to(b, one)) == [(409, "doctor busy")] * 2
        # Into the same free slot: exactly one gets it.
        assert together(to(a, free), to(b, free)) == [(200, None), (409, "doctor busy")]


def test_req_14_simultaneous_swap_of_doctors_never_clashes(committed_desk: Desk) -> None:
    desk = committed_desk
    for round_ in range(20):
        start = slots(round_)[0]
        a = desk.book(starts_at=start).json()["id"]
        b = desk.book(starts_at=start, doctor_id=desk.becker, patient_id=desk.patient_b).json()[
            "id"
        ]

        def to(id_: int, doctor: int, start: datetime = start) -> Callable[[], Any]:
            body = {"doctor_id": doctor, "starts_at": start, "length_minutes": 15}
            return lambda: move(desk, id_, **body)

        assert together(to(a, desk.becker), to(b, desk.rahman)) == [(409, "doctor busy")] * 2


def test_req_14_a_move_holds_the_old_and_the_new_doctor(
    committed_desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Without the old doctor's lock, about 1 in 100 closely timed swaps ended in a deadlock, too
    # few for the test above to notice.
    desk = committed_desk
    id_ = desk.book().json()["id"]
    free: list[int] = []

    def try_locks(_db: Session, _id: int) -> None:
        query = select(StaffUser.id).with_for_update(key_share=True, skip_locked=True)
        with Session(get_engine()) as other:
            free.extend(other.scalars(query))

    monkeypatch.setattr(reminders, "plan_for_appointment", try_locks)
    assert move(desk, id_, doctor_id=desk.becker, length_minutes=15).status_code == 200
    assert desk.actor_id in free
    assert not {desk.rahman, desk.becker} & set(free)


def test_req_17_simultaneous_cancel_and_move_do_not_mix(committed_desk: Desk) -> None:
    desk = committed_desk
    for round_ in range(20):
        one, two, _ = slots(round_)
        id_ = desk.book(starts_at=one).json()["id"]
        result = together(
            lambda id_=id_: cancel(desk, id_),  # type: ignore[misc]
            lambda id_=id_, two=two: move(desk, id_, starts_at=two, length_minutes=15),  # type: ignore[misc]
        )
        assert result in ([(200, None), (200, None)], [(200, None), (409, "already cancelled")])
