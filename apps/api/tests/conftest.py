import logging
import os
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]

# Tests use TEST_DATABASE_URL (from the environment or a .env file) and never DATABASE_URL,
# so a test run can never touch the development database. CI sets DATABASE_URL directly to
# its throwaway test database, so the CI fallback below still works.
_dotenv = {**dotenv_values(REPO_ROOT / ".env"), **dotenv_values(API_DIR / ".env")}
_test_url = os.environ.get("TEST_DATABASE_URL") or _dotenv.get("TEST_DATABASE_URL")
if _test_url:
    os.environ["DATABASE_URL"] = _test_url
os.environ.setdefault("DATABASE_URL", "postgresql://clinic:clinic@localhost:5432/clinicflow_test")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET", "test-only-secret-not-real-" * 3)

from clinicflow_api.appointments.models import Appointment, AuditEntry  # noqa: E402
from clinicflow_api.auth.models import Role, StaffUser  # noqa: E402  (env must be set first)
from clinicflow_api.auth.service import hash_password, issue_token  # noqa: E402
from clinicflow_api.availability.models import TimeOff, WeeklyHours  # noqa: E402
from clinicflow_api.core.clock import get_clock  # noqa: E402
from clinicflow_api.db import get_db, get_engine  # noqa: E402
from clinicflow_api.main import create_app  # noqa: E402
from clinicflow_api.models import Base  # noqa: E402
from clinicflow_api.patients.models import Patient  # noqa: E402
from clinicflow_api.reminders.models import Reminder  # noqa: E402
from clinicflow_api.seed import CONTACT_PHONES, INTAKES, OPENING_HOURS, PATIENTS  # noqa: E402

_migrated = False

# A fictional caller with every required answer (D-11). The log check knows these values too.
NEW_PATIENT = {
    "first_name": "Wilhelmina",
    "last_name": "Drakeford",
    "date_of_birth": "1987-04-23",
    "phone": "+13125550141",
    "reason_for_visit": "Wrist pain after a fall",
    "allergies": "amoxicillin",
    "emergency_contact_name": "Leopold Drakeford",
    "emergency_contact_phone": "+13125550142",
}
OPTIONAL_ANSWERS = {
    "email": "wilhelmina@example.com",
    "address": "12 Fictional Lane, Chicago",
    "current_medications": "loratadine",
    "known_conditions": "hay fever",
}


def _forms(field: object) -> set[str]:
    """Patterns for the ways a value can be written in a log."""
    # A date inside a dict or tuple is logged as datetime.date(1984, 3, 12).
    forms = {re.escape(str(field)), re.escape(repr(field).strip("'"))}
    if us_number := re.fullmatch(r"\+1(\d{3})(\d{3})(\d{4})", str(field)):
        area, exchange, line = us_number.groups()
        forms.add(rf"\(?{area}\)?[ .-]*{exchange}[ .-]*{line}")  # as people type it
    return forms


_NEW_VALUES = (*NEW_PATIENT.values(), *OPTIONAL_ANSWERS.values())
_PATIENT_FIELDS = re.compile(
    r"(?<!\w)("
    + "|".join(
        form
        for record in (*PATIENTS, *INTAKES, CONTACT_PHONES, _NEW_VALUES)
        for field in record
        if field is not None
        for form in _forms(field)
    )
    + r")(?!\w)",
    re.IGNORECASE,
)


def patient_fields_in(records: list[logging.LogRecord]) -> set[str]:
    """Known patient and intake values found in log records, tracebacks included."""
    lines = [f"{logging.Formatter().format(r)} {r.args} {getattr(r, 'meta', '')}" for r in records]
    return set(_PATIENT_FIELDS.findall("\n".join(lines)))


@pytest.fixture(autouse=True)
def no_patient_fields_in_logs(caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """INV-7: every test fails when anything it does logs a known patient's details."""
    caplog.set_level(logging.DEBUG)
    yield
    assert patient_fields_in(caplog.get_records("setup") + caplog.get_records("call")) == set()


def _ensure_migrated() -> None:
    """Bring the test database to the latest Alembic revision, once per test run."""
    global _migrated
    if not _migrated:
        config = Config(str(API_DIR / "alembic.ini"))
        config.attributes["keep_logging"] = True
        command.upgrade(config, "head")
        _migrated = True


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def db_connection() -> Iterator[Connection]:
    """A real Postgres connection inside a transaction that is always rolled back.

    Locally, tests marked `db` are skipped when Postgres is unreachable.
    In CI (CI=true) an unreachable database is a failure, never a skip.
    """
    try:
        conn = get_engine().connect()
    except OperationalError:
        if os.environ.get("CI"):
            raise
        pytest.skip("PostgreSQL not reachable - set TEST_DATABASE_URL in .env to run db tests")
    _ensure_migrated()
    trans = conn.begin()
    try:
        yield conn
    finally:
        trans.rollback()
        conn.close()


@pytest.fixture
def db_session(db_connection: Connection) -> Iterator[Session]:
    """ORM session bound to the rolled-back transaction; commits stay inside it."""
    session = Session(bind=db_connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()


STAFF_PASSWORD = "synthetic-test-password"  # noqa: S105 - test accounts only


class FakeClock:
    """A clock that only moves when a test moves it."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 5, 14, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, by: timedelta) -> None:
        self.now += by


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def api(db_session: Session, clock: FakeClock) -> Iterator[TestClient]:
    """The app on the rolled-back test session and the fake clock."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_clock] = lambda: clock
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def staff_password_hash() -> str:
    return hash_password(STAFF_PASSWORD)


@pytest.fixture
def make_staff(db_session: Session, staff_password_hash: str) -> Callable[..., StaffUser]:
    def make(role: Role, *, disabled: bool = False) -> StaffUser:
        staff = StaffUser(
            email=f"{role.lower()}@test.example.com",
            name=f"Test {role.title()}",
            role=role,
            password_hash=staff_password_hash,
            disabled=disabled,
        )
        db_session.add(staff)
        db_session.commit()
        return staff

    return make


@pytest.fixture
def auth_header(
    make_staff: Callable[..., StaffUser], clock: FakeClock
) -> Callable[[Role], dict[str, str]]:
    """The Authorization header of a new staff user with the given role."""

    def header(role: Role) -> dict[str, str]:
        return {"Authorization": f"Bearer {issue_token(make_staff(role), clock())}"}

    return header


@pytest.fixture
def make_patient(db_session: Session) -> Callable[[int], Patient]:
    """The seeded patient with this number, stored for one test."""

    def make(number: int) -> Patient:
        first, last, born, phone = PATIENTS[number]
        patient = Patient(first_name=first, last_name=last, date_of_birth=born, phone=phone)
        db_session.add(patient)
        db_session.commit()
        return patient

    return make


type AsStaff = Callable[[int, Role], dict[str, str]]


@pytest.fixture
def as_staff(clock: FakeClock) -> AsStaff:
    """The Authorization header of a staff user."""

    def header(staff_id: int, role: Role) -> dict[str, str]:
        token = issue_token(StaffUser(id=staff_id, role=role), clock())
        return {"Authorization": f"Bearer {token}"}

    return header


CHICAGO = ZoneInfo("America/Chicago")


def clinic(day: str, time: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{time}").replace(tzinfo=CHICAGO)


# The fake clock stands at 08:00 clinic time on this Monday.
MONDAY = "2026-01-05"
NINE = clinic(MONDAY, "09:00")


def opening_hours(*doctor_ids: int) -> list[WeeklyHours]:
    """The clinic's opening hours as each doctor's weekly hours."""
    return [
        WeeklyHours(doctor_id=doctor_id, weekday=weekday, start_time=start, end_time=end)
        for doctor_id in doctor_ids
        for weekday, start, end in OPENING_HOURS
    ]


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

    def post(self, path: str, body: dict[str, Any]) -> Any:
        if isinstance(body.get("starts_at"), datetime):
            body = body | {"starts_at": body["starts_at"].isoformat()}
        return self.api.post(f"/appointments{path}", headers=self.header, json=body)

    def book(self, **changes: Any) -> Any:
        """Patient A with Dr. Rahman on Monday 09:00 for 15 minutes, unless changed."""
        body = {
            "patient_id": self.patient_a,
            "doctor_id": self.rahman,
            "starts_at": NINE,
            "length_minutes": 15,
        } | changes
        return self.post("", body)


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
    db_session.flush()
    db_session.add_all(opening_hours(rahman.id, becker.id))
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


def rows(db: Session, model: type[Base]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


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
        db.flush()
        db.add_all(opening_hours(staff[0].id, staff[1].id))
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
            theirs = select(Appointment.id).where(Appointment.doctor_id.in_(doctor_ids))
            db.execute(delete(Reminder).where(Reminder.appointment_id.in_(theirs)))
            db.execute(delete(Appointment).where(Appointment.doctor_id.in_(doctor_ids)))
            db.execute(delete(TimeOff).where(TimeOff.doctor_id.in_(doctor_ids)))
            db.execute(delete(WeeklyHours).where(WeeklyHours.doctor_id.in_(doctor_ids)))
            db.execute(delete(Patient).where(Patient.id.in_([p.id for p in patients])))
            db.execute(delete(StaffUser).where(StaffUser.id.in_([s.id for s in staff])))
            db.commit()
