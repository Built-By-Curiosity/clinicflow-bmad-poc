from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Barrier
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from conftest import FakeClock
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from clinicflow_api.appointments.models import Appointment, AppointmentStatus, AuditEntry
from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import issue_token
from clinicflow_api.core.clock import get_clock
from clinicflow_api.db import get_engine
from clinicflow_api.main import create_app
from clinicflow_api.patients.models import Patient
from clinicflow_api.reminders import service as reminders
from clinicflow_api.seed import PATIENTS

pytestmark = pytest.mark.db

CHICAGO = ZoneInfo("America/Chicago")


def clinic(day: str, time: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{time}").replace(tzinfo=CHICAGO)


# The fake clock stands at 08:00 clinic time on this Monday.
MONDAY = "2026-01-05"
NINE = clinic(MONDAY, "09:00")


@dataclass
class Desk:
    """A receptionist's view of the API, with two doctors and two patients."""

    api: TestClient
    header: dict[str, str]
    actor_id: int
    rahman: int
    becker: int
    patient_a: int
    patient_b: int

    def book(self, **changes: Any) -> Any:
        """Patient A with Dr. Rahman on Monday 09:00 for 15 minutes, unless changed."""
        body = {
            "patient_id": self.patient_a,
            "doctor_id": self.rahman,
            "starts_at": NINE,
            "length_minutes": 15,
        } | changes
        if isinstance(body["starts_at"], datetime):
            body["starts_at"] = body["starts_at"].isoformat()
        return self.api.post("/appointments", headers=self.header, json=body)


@pytest.fixture
def desk(
    api: TestClient,
    db_session: Session,
    clock: FakeClock,
    make_staff: Callable[..., StaffUser],
    make_patient: Callable[[int], Patient],
) -> Desk:
    rahman = make_staff(Role.DOCTOR)
    becker = StaffUser(
        email="becker@test.example.com",
        name="Test Becker",
        role=Role.DOCTOR,
        password_hash="-",  # noqa: S106
    )
    db_session.add(becker)
    db_session.commit()
    receptionist = make_staff(Role.RECEPTIONIST)
    return Desk(
        api=api,
        header={"Authorization": f"Bearer {issue_token(receptionist, clock())}"},
        actor_id=receptionist.id,
        rahman=rahman.id,
        becker=becker.id,
        patient_a=make_patient(0).id,
        patient_b=make_patient(1).id,
    )


def rows(db: Session, model: type[Appointment] | type[AuditEntry]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def assert_refused(desk: Desk, db: Session, status: int, reason: str | None, **body: Any) -> None:
    before = (rows(db, Appointment), rows(db, AuditEntry))
    res = desk.book(**body)
    assert res.status_code == status, res.text
    if reason is not None:
        assert res.json() == {"detail": reason}
    assert (rows(db, Appointment), rows(db, AuditEntry)) == before


def test_req_01_book(desk: Desk, db_session: Session) -> None:
    res = desk.book(length_minutes=30)
    assert res.status_code == 201
    stored = db_session.scalars(select(Appointment)).one()
    assert res.json() == {
        "id": stored.id,
        "patient_id": desk.patient_a,
        "doctor_id": desk.rahman,
        "starts_at": "2026-01-05T15:00:00Z",
        "length_minutes": 30,
        "status": "booked",
    }
    db_session.refresh(stored)
    assert (stored.starts_at, stored.ends_at) == (NINE, NINE + timedelta(minutes=30))


def test_admin_may_book(desk: Desk, make_staff: Callable[..., StaffUser], clock: FakeClock) -> None:
    desk.header = {"Authorization": f"Bearer {issue_token(make_staff(Role.ADMIN), clock())}"}
    assert desk.book().status_code == 201


@pytest.mark.parametrize(
    "change",
    [
        {"length_minutes": 20},  # E04-REQ-02
        {"length_minutes": 0},
        {"starts_at": clinic(MONDAY, "09:10")},  # E04-REQ-03
        {"starts_at": clinic(MONDAY, "09:00:30")},
        {"starts_at": "2026-01-05T09:00:00"},  # no offset
        {"starts_at": "0001-01-01T00:00:00Z"},
        {"starts_at": "9999-12-31T23:45:00Z"},
        {"patient_id": 0},
        {"doctor_id": 2**31},
    ],
)
def test_req_02_03_and_inv_8_invalid_booking_is_422(
    desk: Desk, db_session: Session, change: dict[str, Any]
) -> None:
    assert_refused(desk, db_session, 422, None, **change)


def test_req_04_and_inv_1_doctor_busy(desk: Desk, db_session: Session) -> None:
    assert desk.book(length_minutes=30).status_code == 201
    for start, length in [("09:00", 15), ("09:00", 30), ("09:15", 15), ("08:45", 30)]:
        starts_at = clinic(MONDAY, start)
        other = {"patient_id": desk.patient_b, "starts_at": starts_at, "length_minutes": length}
        assert_refused(desk, db_session, 409, "doctor busy", **other)
    # Touching visits do not overlap.
    for start in ("08:45", "09:30"):
        res = desk.book(patient_id=desk.patient_b, starts_at=clinic(MONDAY, start))
        assert res.status_code == 201


def test_req_05_and_inv_2_patient_busy(desk: Desk, db_session: Session) -> None:
    assert desk.book().status_code == 201
    assert_refused(desk, db_session, 409, "patient busy", doctor_id=desk.becker)
    assert desk.book(doctor_id=desk.becker, patient_id=desk.patient_b).status_code == 201


@pytest.mark.parametrize(
    ("day", "time", "length"),
    [
        ("2026-01-11", "10:00", 15),  # Sunday
        (MONDAY, "17:00", 15),
        (MONDAY, "16:45", 30),
        (MONDAY, "23:45", 30),  # ends on the next day
        ("2026-01-06", "07:45", 15),
        ("2026-01-10", "08:45", 15),  # Saturday
        ("2026-01-10", "13:00", 15),
        ("2026-03-09", "17:00", 15),  # the Monday after the clocks go forward
    ],
)
def test_req_07_and_inv_3_outside_hours(
    desk: Desk, db_session: Session, day: str, time: str, length: int
) -> None:
    starts_at = clinic(day, time)
    assert_refused(
        desk, db_session, 409, "outside hours", starts_at=starts_at, length_minutes=length
    )


@pytest.mark.parametrize(
    ("day", "time", "length"),
    [
        (MONDAY, "08:00", 15),  # exactly now, exactly at opening
        (MONDAY, "16:30", 30),
        ("2026-01-10", "12:45", 15),
        ("2026-03-09", "08:00", 15),
        ("2026-03-09", "16:45", 15),
    ],
)
def test_req_07_edges_of_opening_hours_are_bookable(
    desk: Desk, day: str, time: str, length: int
) -> None:
    assert desk.book(starts_at=clinic(day, time), length_minutes=length).status_code == 201


def test_start_in_the_past_is_refused(desk: Desk, db_session: Session, clock: FakeClock) -> None:
    clock.advance(timedelta(hours=1, seconds=1))
    assert_refused(desk, db_session, 409, "in the past")


def test_req_08_and_inv_6_one_audit_entry_with_ids_only(
    desk: Desk, db_session: Session, clock: FakeClock
) -> None:
    booked = desk.book().json()
    assert desk.book(patient_id=desk.patient_b).status_code == 409
    entry = db_session.scalars(select(AuditEntry)).one()
    assert (entry.actor_id, entry.appointment_id) == (desk.actor_id, booked["id"])
    assert (entry.action, entry.at) == ("created", clock())
    assert entry.changed_fields == ["patient_id", "doctor_id", "starts_at", "ends_at", "status"]


def test_req_09_plans_reminders_once_per_booking(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    planned: list[int] = []
    monkeypatch.setattr(reminders, "plan_for_appointment", lambda _db, id_: planned.append(id_))
    booked = desk.book().json()
    assert desk.book(patient_id=desk.patient_b).status_code == 409
    assert planned == [booked["id"]]


def test_req_08_nothing_is_stored_when_a_later_step_fails(
    desk: Desk, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_db: Session, _id: int) -> None:
        raise RuntimeError

    monkeypatch.setattr(reminders, "plan_for_appointment", fail)
    assert desk.book().status_code == 500
    db_session.rollback()  # what closing the request's session does outside the tests
    assert (rows(db_session, Appointment), rows(db_session, AuditEntry)) == (0, 0)


def test_unknown_patient_or_doctor_is_404(desk: Desk, db_session: Session) -> None:
    unknown = 2**31 - 1
    assert_refused(desk, db_session, 404, "Patient not found", patient_id=unknown)
    assert_refused(desk, db_session, 404, "Doctor not found", doctor_id=unknown)
    assert_refused(desk, db_session, 404, "Doctor not found", doctor_id=desk.actor_id)
    doctor = db_session.get_one(StaffUser, desk.becker)
    doctor.disabled = True
    db_session.commit()
    assert_refused(desk, db_session, 404, "Doctor not found", doctor_id=desk.becker)


def test_inv_5_doctor_role_is_403(desk: Desk, db_session: Session, clock: FakeClock) -> None:
    doctor = db_session.get_one(StaffUser, desk.rahman)
    desk.header = {"Authorization": f"Bearer {issue_token(doctor, clock())}"}
    assert_refused(desk, db_session, 403, None)
    for path in ("/patients", "/doctors"):
        assert desk.api.get(path, headers=desk.header).status_code == 403


def test_lists_for_the_booking_screen(desk: Desk, db_session: Session) -> None:
    patients = desk.api.get("/patients", headers=desk.header).json()
    assert [p["last_name"] for p in patients] == ["Castellan", "Fenwick"]
    assert patients[1] == {
        "id": desk.patient_a,
        "first_name": "Odalys",
        "last_name": "Fenwick",
        "date_of_birth": "1984-03-12",
    }
    db_session.get_one(StaffUser, desk.rahman).disabled = True
    db_session.commit()
    doctors = desk.api.get("/doctors", headers=desk.header).json()
    assert doctors == [{"id": desk.becker, "name": "Test Becker"}]


@pytest.mark.parametrize("same", ["doctor_id", "patient_id"])
def test_inv_1_and_2_the_database_alone_refuses_a_clash(
    desk: Desk, db_session: Session, same: str
) -> None:
    def add(status: AppointmentStatus, **ids: int) -> None:
        end = NINE + timedelta(minutes=15)
        db_session.add(Appointment(starts_at=NINE, ends_at=end, status=status, **ids))
        db_session.commit()

    first = {"doctor_id": desk.rahman, "patient_id": desk.patient_a}
    second = {"doctor_id": desk.becker, "patient_id": desk.patient_b} | {same: first[same]}
    add(AppointmentStatus.CANCELLED, **first)  # a cancelled visit does not hold the slot
    add(AppointmentStatus.BOOKED, **first)
    name = same.removesuffix("_id")
    with pytest.raises(IntegrityError, match=f"ex_appointments_{name}_clash"):
        add(AppointmentStatus.BOOKED, **second)
    db_session.rollback()


@pytest.fixture
def committed_desk(db_connection: Connection, clock: FakeClock) -> Iterator[Desk]:
    """A desk on real, committed data, because a race needs two database connections."""
    app = create_app()
    app.dependency_overrides[get_clock] = lambda: clock
    with Session(get_engine(), expire_on_commit=False) as db:
        staff = [
            StaffUser(email=f"race{n}@test.example.com", name="Race", role=role, password_hash="-")  # noqa: S106
            for n, role in enumerate((Role.DOCTOR, Role.DOCTOR, Role.RECEPTIONIST))
        ]
        patients = [
            Patient(first_name=first, last_name=last, date_of_birth=born, phone=phone)
            for first, last, born, phone in PATIENTS[:2]
        ]
        db.add_all([*staff, *patients])
        db.commit()
        try:
            with TestClient(app) as api:
                yield Desk(
                    api=api,
                    header={"Authorization": f"Bearer {issue_token(staff[2], clock())}"},
                    actor_id=staff[2].id,
                    rahman=staff[0].id,
                    becker=staff[1].id,
                    patient_a=patients[0].id,
                    patient_b=patients[1].id,
                )
        finally:
            db.execute(delete(AuditEntry).where(AuditEntry.actor_id == staff[2].id))
            doctor_ids = [staff[0].id, staff[1].id]
            db.execute(delete(Appointment).where(Appointment.doctor_id.in_(doctor_ids)))
            db.execute(delete(Patient).where(Patient.id.in_([p.id for p in patients])))
            db.execute(delete(StaffUser).where(StaffUser.id.in_([s.id for s in staff])))
            db.commit()


@pytest.mark.parametrize("busy", ["doctor", "patient"])
def test_req_06_of_two_simultaneous_clashes_exactly_one_is_booked(
    committed_desk: Desk, busy: str
) -> None:
    desk = committed_desk
    other = {"patient_id": desk.patient_b} if busy == "doctor" else {"doctor_id": desk.becker}
    with ThreadPoolExecutor(2) as pool:
        for round_ in range(20):
            starts_at = (NINE + timedelta(minutes=15 * round_)).astimezone(UTC)
            barrier = Barrier(2)

            def request(
                change: dict[str, int], starts_at: datetime = starts_at, barrier: Barrier = barrier
            ) -> tuple[int, str | None]:
                barrier.wait()
                res = desk.book(starts_at=starts_at, **change)
                return res.status_code, res.json().get("detail")

            assert sorted(pool.map(request, ({}, other))) == [(201, None), (409, f"{busy} busy")]
