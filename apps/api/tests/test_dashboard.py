"""CLIN-9: free slots, a doctor's own day and the daily counts."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from conftest import CHICAGO, MONDAY, AsStaff, Desk, FakeClock, clinic
from sqlalchemy import delete
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.availability.models import TimeOff, WeeklyHours
from clinicflow_api.patients.models import Intake

pytestmark = pytest.mark.db

TUESDAY = "2026-01-06"


def get(desk: Desk, path: str, header: dict[str, str] | None = None, day: str | None = None) -> Any:
    params = {"date": day} if day else {}
    return desk.api.get(f"/dashboard{path}", headers=header or desk.header, params=params)


def free(desk: Desk, doctor_id: int, day: str = TUESDAY) -> list[str]:
    """The doctor's free starts as clinic times."""
    res = get(desk, "/free-slots", day=day)
    assert (res.status_code, res.json()["date"]) == (200, day)
    [starts] = [d["starts"] for d in res.json()["doctors"] if d["doctor_id"] == doctor_id]
    local = [datetime.fromisoformat(s).astimezone(CHICAGO) for s in starts]
    assert {t.date().isoformat() for t in local} <= {day}
    return [f"{t:%H:%M}" for t in local]


def quarters(start_hour: int, end_hour: int) -> list[str]:
    return [f"{h:02}:{m:02}" for h in range(start_hour, end_hour) for m in (0, 15, 30, 45)]


@pytest.fixture
def admin(make_staff: Callable[..., StaffUser], as_staff: AsStaff) -> dict[str, str]:
    return as_staff(make_staff(Role.ADMIN).id, Role.ADMIN)


def test_req_02_free_slots_leave_out_the_booked_time(desk: Desk) -> None:
    booked = desk.book(starts_at=clinic(TUESDAY, "09:00"), length_minutes=30).json()["id"]
    whole_day = quarters(8, 17)
    assert free(desk, desk.rahman) == [t for t in whole_day if t not in ("09:00", "09:15")]
    assert free(desk, desk.becker) == whole_day
    desk.post(f"/{booked}/cancel", {"reason": "caller is away"})
    assert free(desk, desk.rahman) == whole_day


def test_req_02_free_slots_follow_hours_time_off_and_the_clock(
    desk: Desk, db_session: Session, clock: FakeClock
) -> None:
    db_session.execute(delete(WeeklyHours).where(WeeklyHours.doctor_id == desk.rahman))
    start, end = clinic(MONDAY, "08:00").time(), clinic(MONDAY, "10:00").time()
    later, close = clinic(MONDAY, "13:00").time(), clinic(MONDAY, "14:00").time()
    for opens, closes in ((start, end), (later, close)):
        db_session.add(
            WeeklyHours(doctor_id=desk.rahman, weekday=0, start_time=opens, end_time=closes)
        )
    off = clinic(MONDAY, "13:20"), clinic(MONDAY, "13:40")
    db_session.add(TimeOff(doctor_id=desk.rahman, starts_at=off[0], ends_at=off[1]))
    db_session.commit()
    clock.now = clinic(MONDAY, "09:15")
    assert free(desk, desk.rahman, MONDAY) == ["09:15", "09:30", "09:45", "13:00", "13:45"]
    clock.now = clinic(MONDAY, "09:16")
    assert free(desk, desk.rahman, MONDAY)[0] == "09:30"
    assert free(desk, desk.rahman, TUESDAY) == []


def test_req_02_every_free_slot_can_be_booked(desk: Desk) -> None:
    desk.book(starts_at=clinic(TUESDAY, "09:00"), length_minutes=30)
    res = get(desk, "/free-slots", day=TUESDAY).json()
    starts = next(d["starts"] for d in res["doctors"] if d["doctor_id"] == desk.rahman)
    assert len(starts) == 34
    for start in starts:
        res = desk.book(starts_at=start, patient_id=desk.patient_b)
        assert res.status_code == 201, start
    assert free(desk, desk.rahman) == []


@pytest.mark.parametrize("day", ["2026-03-09", "2026-11-02"])
def test_req_02_free_slots_after_a_clock_change(desk: Desk, day: str) -> None:
    assert free(desk, desk.rahman, day) == quarters(8, 17)


@pytest.mark.parametrize(
    ("sunday", "first_hours"),
    [("2026-03-08", quarters(0, 2)), ("2026-11-01", quarters(0, 1) + quarters(1, 2) * 2)],
)
def test_req_02_free_slots_on_the_day_of_a_clock_change(
    desk: Desk, db_session: Session, sunday: str, first_hours: list[str]
) -> None:
    opens, closes = clinic(MONDAY, "00:00").time(), clinic(MONDAY, "04:00").time()
    db_session.add(WeeklyHours(doctor_id=desk.rahman, weekday=6, start_time=opens, end_time=closes))
    db_session.commit()
    # 02:00 to 03:00 is skipped in March; in November 01:00 to 02:00 comes twice.
    rest = quarters(3, 4) if sunday == "2026-03-08" else quarters(2, 4)
    assert free(desk, desk.rahman, sunday) == first_hours + rest


def test_req_02_free_slots_leave_out_disabled_doctors(desk: Desk, db_session: Session) -> None:
    db_session.get_one(StaffUser, desk.becker).disabled = True
    db_session.commit()
    doctors = get(desk, "/free-slots", day=TUESDAY).json()["doctors"]
    assert [d["doctor_id"] for d in doctors] == [desk.rahman]


def test_req_04_a_doctor_sees_only_their_booked_appointments(
    desk: Desk, as_staff: AsStaff, db_session: Session
) -> None:
    db_session.add(
        Intake(
            patient_id=desk.patient_a,
            reason_for_visit="Yearly check-up",
            allergies="penicillin",
            emergency_contact_name="Corwin Fenwick",
            emergency_contact_phone="+13125550121",
        )
    )
    db_session.commit()
    late = desk.book(starts_at=clinic(TUESDAY, "11:00"), length_minutes=30).json()["id"]
    early = desk.book(starts_at=clinic(TUESDAY, "09:00"), patient_id=desk.patient_b).json()["id"]
    cancelled = desk.book(starts_at=clinic(TUESDAY, "10:00")).json()["id"]
    desk.post(f"/{cancelled}/cancel", {"reason": "caller is away"})
    desk.book(starts_at=clinic(TUESDAY, "14:00"), doctor_id=desk.becker)
    desk.book(starts_at=clinic(MONDAY, "14:00"))

    me = as_staff(desk.rahman, Role.DOCTOR)
    body = get(desk, f"/doctors/{desk.rahman}", me, TUESDAY).json()
    assert body["date"] == TUESDAY
    assert [
        (a["id"], a["patient_name"], a["length_minutes"], a["reason_for_visit"])
        for a in body["appointments"]
    ] == [
        (early, "Bram Castellan", 15, None),
        (late, "Odalys Fenwick", 30, "Yearly check-up"),
    ]
    assert set(body["appointments"][0]) == {
        "id",
        "starts_at",
        "length_minutes",
        "patient_name",
        "reason_for_visit",
    }


def test_req_05_and_inv_5_roles(desk: Desk, as_staff: AsStaff, admin: dict[str, str]) -> None:
    me = as_staff(desk.rahman, Role.DOCTOR)
    mine = f"/doctors/{desk.rahman}"
    for path, header, status in (
        (f"/doctors/{desk.becker}", me, 403),
        (mine, me, 200),
        (mine, desk.header, 403),
        (mine, admin, 403),
        ("/free-slots", me, 403),
        ("/free-slots", desk.header, 200),
        ("/free-slots", admin, 200),
        ("/counts", me, 403),
        ("/counts", desk.header, 403),
        ("/counts", admin, 200),
    ):
        assert get(desk, path, header).status_code == status, path


def test_req_07_counts_of_the_appointments_scheduled_for_the_day(
    desk: Desk, make_staff: Callable[..., StaffUser], as_staff: AsStaff, clock: FakeClock
) -> None:
    def book(day: str, time: str, **changes: Any) -> int:
        res = desk.book(starts_at=clinic(day, time), **changes)
        assert res.status_code == 201
        id_: int = res.json()["id"]
        return id_

    def cancel(id_: int) -> None:
        assert desk.post(f"/{id_}/cancel", {"reason": "caller is away"}).status_code == 200

    day = "2026-01-07"
    for time in ("08:00", "08:30", "09:00", "09:30"):
        book(day, time)
    book(day, "08:00", doctor_id=desk.becker, patient_id=desk.patient_b)
    in_time, late = book(day, "15:00"), book(day, "16:00")
    cancel(book("2026-01-08", "08:00"))
    book("2026-01-08", "09:00")
    cancel(in_time)
    clock.now = clinic(day, "07:00")
    desk.header = as_staff(desk.actor_id, Role.RECEPTIONIST)  # the old token has expired
    cancel(late)
    admin = as_staff(make_staff(Role.ADMIN).id, Role.ADMIN)
    expected = {
        "date": day,
        "appointments": 5,
        "cancellations": 2,
        "late_cancellations": 1,
        "reminders_queued": 5,  # one SMS each: these patients have no email
    }
    assert get(desk, "/counts", admin, day).json() == expected
    assert get(desk, "/counts", admin).json() == expected  # it is the clinic's today by now


def test_req_08_today_is_the_clinics_date(
    desk: Desk, as_staff: AsStaff, make_staff: Callable[..., StaffUser], clock: FakeClock
) -> None:
    id_ = desk.book().json()["id"]
    desk.book(starts_at=clinic(TUESDAY, "09:00"))
    clock.now = datetime(2026, 1, 6, 5, 30, tzinfo=UTC)  # still 23:30 on Monday in Chicago
    me = as_staff(desk.rahman, Role.DOCTOR)
    body = get(desk, f"/doctors/{desk.rahman}", me).json()
    assert (body["date"], [a["id"] for a in body["appointments"]]) == (MONDAY, [id_])
    admin = as_staff(make_staff(Role.ADMIN).id, Role.ADMIN)
    counts = get(desk, "/counts", admin).json()
    assert (counts["date"], counts["appointments"]) == (MONDAY, 1)
    front_desk = as_staff(desk.actor_id, Role.RECEPTIONIST)
    assert get(desk, "/free-slots", front_desk).json()["date"] == MONDAY


@pytest.mark.parametrize("day", ["2026-02-30", "today", "9999-12-31"])
def test_bad_date_is_422(desk: Desk, day: str) -> None:
    assert get(desk, "/free-slots", day=day).status_code == 422
