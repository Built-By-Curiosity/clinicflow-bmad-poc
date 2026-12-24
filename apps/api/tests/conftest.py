import os
from collections.abc import Iterator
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
os.environ.setdefault("JWT_SECRET", "test-only-secret-not-real")

from clinicflow_api.db import get_engine  # noqa: E402  (env must be set first)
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
