"""INV-7: the log check in conftest works, and unexpected errors do not reach the logs whole."""

import logging
from collections.abc import Callable

import pytest
from conftest import patient_fields_in
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role
from clinicflow_api.core.logging import get_logger
from clinicflow_api.main import create_app
from clinicflow_api.seed import PATIENTS

FIRST, LAST, BORN, PHONE = PATIENTS[0]


def test_req_13_the_check_sees_every_field_and_tracebacks(caplog: pytest.LogCaptureFixture) -> None:
    log = get_logger("clinicflow_api.main")
    log.info("booked for %s", FIRST)
    log.info("called from (312) 555-0101 or 312.555.0101")
    log.info("x", extra={"meta": {"phone": PHONE, "born": BORN}})
    try:
        raise ValueError(f"{LAST.upper()} born {BORN}")
    except ValueError:
        log.exception("failed")
    assert patient_fields_in(caplog.records) == {
        FIRST,
        LAST.upper(),
        str(BORN),
        repr(BORN),
        PHONE,
        "(312) 555-0101",
        "312.555.0101",
    }
    caplog.clear()  # these leaks were deliberate; the suite-wide check would fail on them


def test_inv_7_unexpected_error_logs_its_type_and_place_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError(f"{FIRST} {LAST} {PHONE}")

    # TestClient raises anything that would reach the server, which prints it in full.
    origin = {"Origin": "http://localhost:5173"}
    res = TestClient(app).get("/boom", headers=origin)
    assert (res.status_code, res.json()) == (500, {"detail": "Internal server error"})
    assert res.headers["access-control-allow-origin"] == origin["Origin"]
    [record] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert record.__dict__["meta"]["error_type"] == "RuntimeError"
    assert record.__dict__["meta"]["where"].startswith("test_logs.py:")


@pytest.mark.db
def test_inv_7_sqlalchemy_does_not_add_the_parameters_to_its_errors(db_session: Session) -> None:
    with pytest.raises(SQLAlchemyError) as exc:
        db_session.execute(text("INSERT INTO no_such_table VALUES (:name)"), {"name": LAST})
    assert LAST not in str(exc.value)


@pytest.mark.db
def test_failed_query_is_logged_with_our_own_file_and_line(
    api: TestClient,
    auth_header: Callable[[Role], dict[str, str]],
    db_session: Session,
    caplog: pytest.LogCaptureFixture,
) -> None:
    header = auth_header(Role.RECEPTIONIST)
    db_session.execute(text("ALTER TABLE patients RENAME TO patients_gone"))  # rolled back
    res = api.post("/patients/search", headers=header, json={"phone": PHONE})
    assert res.status_code == 500
    [record] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    # Not the place in psycopg where every failing query is raised.
    assert record.__dict__["meta"]["where"].startswith("patients/service.py:")
