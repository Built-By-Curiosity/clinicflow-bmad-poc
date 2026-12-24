import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET", "test-only-secret-not-real")
os.environ.setdefault("DATABASE_URL", "postgresql://clinic:clinic@localhost:5432/clinicflow_test")

from clinicflow_api.db import get_engine  # noqa: E402  (env must be set first)
from clinicflow_api.main import create_app  # noqa: E402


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
        pytest.skip("PostgreSQL not reachable - set DATABASE_URL to run db tests")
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
