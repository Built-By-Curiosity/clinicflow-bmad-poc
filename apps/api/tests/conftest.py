import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import Connection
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

from clinicflow_api.auth.models import Role, StaffUser  # noqa: E402  (env must be set first)
from clinicflow_api.auth.service import hash_password, issue_token  # noqa: E402
from clinicflow_api.core.clock import get_clock  # noqa: E402
from clinicflow_api.db import get_db, get_engine  # noqa: E402
from clinicflow_api.main import create_app  # noqa: E402

_migrated = False


def _ensure_migrated() -> None:
    """Bring the test database to the latest Alembic revision, once per test run."""
    global _migrated
    if not _migrated:
        command.upgrade(Config(str(API_DIR / "alembic.ini")), "head")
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
