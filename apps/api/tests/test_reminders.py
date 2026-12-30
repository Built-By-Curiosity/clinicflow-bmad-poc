"""CLIN-10, 11: reminders are planned with the appointment and sent once by the scheduler."""

import asyncio
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any

import pytest
from conftest import MONDAY, NINE, AsStaff, Desk, FakeClock, clinic, rows
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from clinicflow_api import main
from clinicflow_api.appointments.models import Appointment
from clinicflow_api.auth.models import Role
from clinicflow_api.availability.models import WeeklyHours
from clinicflow_api.db import get_engine
from clinicflow_api.patients.models import Patient
from clinicflow_api.reminders import scheduler
from clinicflow_api.reminders import service as reminder_service
from clinicflow_api.reminders.models import Channel, Reminder, ReminderStatus
from clinicflow_api.reminders.sender import MockSender
from clinicflow_api.reminders.service import cancel_for_appointment, send_due

db_test = pytest.mark.db

THURSDAY = clinic("2026-01-08", "10:00")
DUE = clinic("2026-01-07", "10:00")
BOTH = ["email", "sms"]


@pytest.fixture
def with_email(desk: Desk, db_session: Session) -> Desk:
    """The desk, with an email address for patient A."""
    db_session.get_one(Patient, desk.patient_a).email = "odalys@example.com"
    db_session.commit()
    return desk


@pytest.fixture
def run(db_session: Session, clock: FakeClock) -> Callable[[], None]:
    return lambda: send_due(db_session, MockSender(), clock)


def reminders(db: Session, status: str) -> list[tuple[str, datetime]]:
    found = db.scalars(select(Reminder).where(Reminder.status == status))
    return sorted((r.channel.value, r.due_at) for r in found)


def mock_log(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    return [
        r.__dict__["meta"] for r in caplog.records if r.name == "clinicflow_api.reminders.sender"
    ]


@db_test
def test_req_01_a_booking_a_day_or_more_ahead_queues_both(
    with_email: Desk, db_session: Session, clock: FakeClock
) -> None:
    clock.now = NINE
    assert with_email.book(starts_at=THURSDAY).status_code == 201
    assert reminders(db_session, "queued") == [(channel, DUE) for channel in BOTH]


HOUR = timedelta(hours=1)
SECOND = timedelta(seconds=1)


@db_test
@pytest.mark.parametrize(
    ("ahead", "notice"),
    [
        (24 * HOUR, 24 * HOUR),
        (24 * HOUR - SECOND, 2 * HOUR),
        (10 * HOUR, 2 * HOUR),
        (2 * HOUR, 2 * HOUR),
        (2 * HOUR - SECOND, None),
        (1.5 * HOUR, None),
    ],
)
def test_req_06_and_07_the_notice_depends_on_how_far_ahead_it_is_booked(
    with_email: Desk,
    db_session: Session,
    clock: FakeClock,
    as_staff: AsStaff,
    ahead: timedelta,
    notice: timedelta | None,
) -> None:
    start = clinic("2026-01-06", "09:00")
    clock.now = start - ahead
    with_email.header = as_staff(with_email.actor_id, Role.RECEPTIONIST)  # the old one expired
    assert with_email.book(starts_at=start).status_code == 201
    expected = [] if notice is None else [(channel, start - notice) for channel in BOTH]
    assert reminders(db_session, "queued") == expected
    assert rows(db_session, Reminder) == len(expected)


@db_test
def test_req_08_short_notice_without_email_is_sms_only(desk: Desk, db_session: Session) -> None:
    desk.book(starts_at=NINE + 4 * HOUR)
    assert reminders(db_session, "queued") == [("sms", NINE + 2 * HOUR)]


@db_test
@pytest.mark.parametrize(
    ("sunday", "due"),
    [  # the clocks change at 02:00 on both Sundays
        ("2026-03-08", clinic("2026-03-07", "08:00")),
        ("2026-11-01", clinic("2026-10-31", "10:00")),
    ],
)
def test_req_01_due_24_elapsed_hours_before_across_a_clock_change(
    with_email: Desk, db_session: Session, sunday: str, due: datetime
) -> None:
    opens, closes = clinic(MONDAY, "08:00").time(), clinic(MONDAY, "17:00").time()
    db_session.add(
        WeeklyHours(doctor_id=with_email.rahman, weekday=6, start_time=opens, end_time=closes)
    )
    db_session.commit()
    assert with_email.book(starts_at=clinic(sunday, "09:00")).status_code == 201
    assert reminders(db_session, "queued") == [(channel, due) for channel in BOTH]


@db_test
@pytest.mark.parametrize("seconds_after_due", [0, 30])
def test_req_02_to_05_due_reminders_are_sent_once_and_recorded(
    with_email: Desk,
    db_session: Session,
    clock: FakeClock,
    run: Callable[[], None],
    caplog: pytest.LogCaptureFixture,
    seconds_after_due: int,
) -> None:
    id_ = with_email.book(starts_at=THURSDAY).json()["id"]
    clock.now = DUE - timedelta(seconds=1)
    run()
    assert (rows(db_session, Reminder), len(reminders(db_session, "queued"))) == (2, 2)
    assert mock_log(caplog) == []

    clock.now = DUE + timedelta(seconds=seconds_after_due)
    run()
    sent = db_session.scalars(select(Reminder)).all()
    assert {(r.status, r.sent_at) for r in sent} == {(ReminderStatus.SENT, clock.now)}
    # Exactly these fields: nothing about the patient.
    assert sorted(mock_log(caplog), key=lambda m: m["channel"]) == [
        {"appointment_id": id_, "channel": channel, "sent_at": clock.now.isoformat()}
        for channel in BOTH
    ]
    clock.advance(timedelta(seconds=30))
    run()
    assert len(mock_log(caplog)) == 2


@db_test
def test_req_08_a_patient_without_email_gets_sms_only(desk: Desk, db_session: Session) -> None:
    desk.book(starts_at=THURSDAY)
    assert reminders(db_session, "queued") == [("sms", DUE)]


def move(desk: Desk, id_: int, starts_at: datetime) -> None:
    body = {"doctor_id": desk.rahman, "starts_at": starts_at, "length_minutes": 15}
    assert desk.post(f"/{id_}/reschedule", body).status_code == 200


@db_test
def test_req_09_a_reschedule_replaces_queued_reminders(
    with_email: Desk, db_session: Session
) -> None:
    id_ = with_email.book(starts_at=THURSDAY).json()["id"]
    move(with_email, id_, THURSDAY + timedelta(days=1))
    assert reminders(db_session, "cancelled") == [(channel, DUE) for channel in BOTH]
    new_due = DUE + timedelta(days=1)
    assert reminders(db_session, "queued") == [(channel, new_due) for channel in BOTH]


@db_test
@pytest.mark.parametrize(("hours_ahead", "queued"), [(5, 2), (2, 2), (1, 0)])
def test_req_09_a_move_closer_follows_the_short_notice_rule(
    with_email: Desk, db_session: Session, clock: FakeClock, hours_ahead: int, queued: int
) -> None:
    id_ = with_email.book(starts_at=THURSDAY).json()["id"]
    start = clock() + hours_ahead * HOUR
    move(with_email, id_, start)
    assert reminders(db_session, "cancelled") == [(channel, DUE) for channel in BOTH]
    new = [(channel, start - 2 * HOUR) for channel in BOTH]
    assert reminders(db_session, "queued") == new[:queued]


@db_test
@pytest.mark.parametrize("status", ["queued", "sent"])
@pytest.mark.parametrize("change", ["doctor", "length"])
def test_req_09_the_same_start_brings_no_other_reminder(
    desk: Desk,
    db_session: Session,
    clock: FakeClock,
    run: Callable[[], None],
    as_staff: AsStaff,
    status: str,
    change: str,
) -> None:
    id_ = desk.book(starts_at=THURSDAY).json()["id"]
    if status == "sent":
        clock.now = DUE
        run()
        clock.advance(4 * HOUR)
        desk.header = as_staff(desk.actor_id, Role.RECEPTIONIST)  # the old token has expired
    body = {
        "doctor_id": desk.becker if change == "doctor" else desk.rahman,
        "starts_at": THURSDAY,
        "length_minutes": 30 if change == "length" else 15,
    }
    assert desk.post(f"/{id_}/reschedule", body).status_code == 200
    assert reminders(db_session, status) == [("sms", DUE)]
    assert rows(db_session, Reminder) == 1


@db_test
def test_req_09_a_sent_reminder_stays_sent(
    desk: Desk, db_session: Session, clock: FakeClock, run: Callable[[], None]
) -> None:
    id_ = desk.book(starts_at=clinic("2026-01-06", "08:00")).json()["id"]  # due at once
    run()
    move(desk, id_, THURSDAY)
    assert reminders(db_session, "sent") == [("sms", clock.now)]
    assert reminders(db_session, "queued") == [("sms", DUE)]


@db_test
def test_req_10_a_cancelled_appointment_sends_nothing(
    with_email: Desk,
    db_session: Session,
    clock: FakeClock,
    run: Callable[[], None],
    caplog: pytest.LogCaptureFixture,
) -> None:
    id_ = with_email.book(starts_at=THURSDAY).json()["id"]
    assert with_email.post(f"/{id_}/cancel", {"reason": "caller is away"}).status_code == 200
    clock.now = DUE
    run()
    assert mock_log(caplog) == []
    assert reminders(db_session, "cancelled") == [(channel, DUE) for channel in BOTH]


@db_test
@pytest.mark.parametrize(("before_start", "status"), [(1, "sent"), (0, "cancelled")])
def test_overdue_reminders_are_sent_late_only_before_the_start(
    desk: Desk,
    db_session: Session,
    clock: FakeClock,
    run: Callable[[], None],
    caplog: pytest.LogCaptureFixture,
    before_start: int,
    status: str,
) -> None:
    desk.book(starts_at=THURSDAY)
    clock.now = THURSDAY - timedelta(minutes=before_start)
    run()
    assert reminders(db_session, status) == [("sms", DUE)]
    assert len(mock_log(caplog)) == before_start


@db_test
def test_a_failed_send_is_tried_again_and_holds_up_no_other(
    with_email: Desk, db_session: Session, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    class NoSms(MockSender):
        def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
            if channel == Channel.SMS:
                patient = db_session.get_one(Patient, with_email.patient_a)
                raise RuntimeError(f"no signal for {patient.first_name} {patient.phone}")
            super().send(appointment_id, channel, at)

    with_email.book(starts_at=THURSDAY)
    clock.now = DUE
    send_due(db_session, NoSms(), clock)
    assert reminders(db_session, "sent") == [("email", DUE)]
    assert reminders(db_session, "queued") == [("sms", DUE)]
    [error] = [r for r in caplog.records if r.levelname == "ERROR"]
    assert error.__dict__["meta"]["error_type"] == "RuntimeError"
    assert error.__dict__["meta"]["where"].startswith("reminders/service.py:")
    clock.advance(timedelta(seconds=30))
    send_due(db_session, MockSender(), clock)
    assert reminders(db_session, "sent") == [(channel, DUE) for channel in BOTH]


@db_test
def test_the_database_allows_one_queued_reminder_per_channel(
    desk: Desk, db_session: Session
) -> None:
    id_ = desk.book(starts_at=THURSDAY).json()["id"]
    twin = Reminder(
        appointment_id=id_, channel=Channel.SMS, due_at=DUE, status=ReminderStatus.QUEUED
    )
    db_session.add(twin)
    with pytest.raises(IntegrityError, match="uq_reminders_queued"):
        db_session.flush()
    db_session.rollback()


@db_test
def test_a_refused_booking_or_move_changes_no_reminders(desk: Desk, db_session: Session) -> None:
    desk.book(starts_at=THURSDAY)
    assert desk.book(starts_at=THURSDAY, patient_id=desk.patient_b).status_code == 409
    other = desk.book(starts_at=NINE + timedelta(days=2)).json()["id"]
    before = reminders(db_session, "queued")
    body = {"doctor_id": desk.rahman, "starts_at": THURSDAY, "length_minutes": 15}
    assert desk.post(f"/{other}/reschedule", body).status_code == 409
    assert reminders(db_session, "queued") == before
    assert (rows(db_session, Reminder), rows(db_session, Appointment)) == (2, 2)


@db_test
def test_a_booking_that_fails_after_planning_leaves_no_reminder(
    desk: Desk, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = reminder_service.plan_for_appointment

    def plan_then_fail(db: Session, id_: int) -> None:
        plan(db, id_)
        db.flush()
        assert rows(db, Reminder) == 1
        raise RuntimeError

    monkeypatch.setattr(reminder_service, "plan_for_appointment", plan_then_fail)
    assert desk.book(starts_at=THURSDAY).status_code == 500
    db_session.rollback()  # what closing the request's session does outside the tests
    assert rows(db_session, Reminder) == 0


@db_test
def test_a_change_of_doctor_keeps_a_reminder_that_is_due(
    desk: Desk, db_session: Session, clock: FakeClock, run: Callable[[], None]
) -> None:
    id_ = desk.book(starts_at=clinic("2026-01-06", "08:00")).json()["id"]  # due at once
    clock.advance(timedelta(seconds=10))
    body = {
        "doctor_id": desk.becker,
        "starts_at": clinic("2026-01-06", "08:00"),
        "length_minutes": 15,
    }
    assert desk.post(f"/{id_}/reschedule", body).status_code == 200
    run()
    assert len(reminders(db_session, "sent")) == rows(db_session, Reminder) == 1


@db_test
def test_req_02_the_real_run_sends_through_the_mock_sender(
    committed_desk: Desk,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    id_ = committed_desk.book(starts_at=THURSDAY).json()["id"]
    monkeypatch.setattr(scheduler, "utc_now", clock)
    clock.now = DUE
    stop = threading.Event()
    stop.set()
    scheduler._run_once(stop)
    assert mock_log(caplog) == []  # the server is stopping
    scheduler._run_once(threading.Event())
    assert [m["appointment_id"] for m in mock_log(caplog)] == [id_]
    with Session(get_engine()) as db:
        assert reminders(db, "sent") == [("sms", DUE)]


@db_test
def test_req_10_a_cancellation_during_the_run_stops_the_reminder(
    committed_desk: Desk, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    first = committed_desk.book(starts_at=THURSDAY - timedelta(hours=1)).json()["id"]
    second = committed_desk.book(starts_at=THURSDAY).json()["id"]

    class CancelsTheSecond(MockSender):
        def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
            super().send(appointment_id, channel, at)
            with Session(get_engine()) as other:
                cancel_for_appointment(other, second)
                other.commit()

    clock.now = DUE
    with Session(get_engine()) as db:
        send_due(db, CancelsTheSecond(), clock)
        assert [m["appointment_id"] for m in mock_log(caplog)] == [first]
        assert reminders(db, "cancelled") == [("sms", DUE)]


@db_test
def test_req_10_a_cancellation_between_the_claim_and_the_send_wins(
    committed_desk: Desk,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    id_ = committed_desk.book(starts_at=THURSDAY).json()["id"]
    clock.now = DUE
    claim = reminder_service._claim

    def claim_then_cancel(db: Session, reminder_id: int, clock: FakeClock) -> bool:
        claimed = claim(db, reminder_id, clock)
        with Session(get_engine()) as other:
            assert reminders(other, "sending") == [("sms", DUE)]
            cancel_for_appointment(other, id_)
            other.commit()
        return claimed

    monkeypatch.setattr(reminder_service, "_claim", claim_then_cancel)
    with Session(get_engine()) as db:
        send_due(db, MockSender(), clock)
        assert mock_log(caplog) == []
        assert reminders(db, "cancelled") == [("sms", DUE)]


@db_test
def test_req_10_a_cancellation_waits_for_a_send_in_progress(
    committed_desk: Desk, clock: FakeClock
) -> None:
    id_ = committed_desk.book(starts_at=THURSDAY).json()["id"]
    clock.now = DUE

    class CannotCancelNow(MockSender):
        def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
            with Session(get_engine()) as other:
                other.execute(text("SET LOCAL lock_timeout = '200ms'"))
                with pytest.raises(OperationalError, match="lock timeout"):
                    cancel_for_appointment(other, id_)
            super().send(appointment_id, channel, at)

    with Session(get_engine()) as db:
        send_due(db, CannotCancelNow(), clock)
        assert reminders(db, "sent") == [("sms", DUE)]
        cancel_for_appointment(db, id_)
        db.commit()
        assert reminders(db, "sent") == [("sms", DUE)]


class CrashError(BaseException):
    """The process dies here: not an Exception, so nothing in the scheduler can handle it."""


@db_test
@pytest.mark.parametrize("accepted", [True, False])
def test_req_11_a_reminder_cut_off_by_a_crash_is_not_sent_again(
    committed_desk: Desk, clock: FakeClock, caplog: pytest.LogCaptureFixture, accepted: bool
) -> None:
    class Dies(MockSender):
        def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
            if accepted:
                super().send(appointment_id, channel, at)
            raise CrashError

    committed_desk.book(starts_at=THURSDAY)
    clock.now = DUE
    with pytest.raises(CrashError), Session(get_engine()) as db:
        send_due(db, Dies(), clock)
    clock.advance(timedelta(seconds=30))
    with Session(get_engine()) as db:
        send_due(db, MockSender(), clock)
        assert len(mock_log(caplog)) == accepted
        assert reminders(db, "sending") == [("sms", DUE)]


@db_test
def test_req_11_two_schedulers_at_once_send_each_reminder_once(
    committed_desk: Desk, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    ids = [
        committed_desk.book(starts_at=THURSDAY - n * timedelta(minutes=15)).json()["id"]
        for n in range(8)
    ]
    clock.now = DUE
    together = threading.Barrier(2, timeout=5)

    class SecondRunMeanwhile(MockSender):
        """Both runs have read the same list before either sends its first reminder."""

        def __init__(self) -> None:
            self.first = True

        def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
            if self.first:
                self.first = False
                together.wait()
            super().send(appointment_id, channel, at)

    def scheduler_run() -> None:
        with Session(get_engine()) as db:
            send_due(db, SecondRunMeanwhile(), clock)

    with ThreadPoolExecutor(2) as pool:
        for finished in [pool.submit(scheduler_run) for _ in range(2)]:
            finished.result()
    assert sorted(m["appointment_id"] for m in mock_log(caplog)) == ids


@db_test
def test_req_10_a_cancellation_that_is_not_yet_saved_holds_the_reminder_back(
    committed_desk: Desk, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    id_ = committed_desk.book(starts_at=THURSDAY).json()["id"]
    clock.now = DUE
    with get_engine().connect() as conn, Session(conn) as db, Session(get_engine()) as other:
        db.execute(text("SET lock_timeout = '2s'"))  # waiting is a failure too, not a hang
        db.commit()
        cancel_for_appointment(other, id_)
        send_due(db, MockSender(), clock)
        assert [r for r in caplog.records if r.levelname == "ERROR"] == []
        assert mock_log(caplog) == []
        other.rollback()
        send_due(db, MockSender(), clock)
        assert len(mock_log(caplog)) == 1
        db.execute(text("RESET lock_timeout"))
        db.commit()


def test_req_02_the_server_runs_the_scheduler_and_survives_a_failed_run(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runs: list[int] = []

    def run_once(_stop: threading.Event) -> None:
        runs.append(1)
        if len(runs) == 1:
            raise RuntimeError("the text of an error is never logged")

    async def wait_for_runs(count: int) -> None:
        async with asyncio.timeout(5):
            while len(runs) < count:
                await asyncio.sleep(0.01)

    async def serve(app: FastAPI) -> int:
        async with app.router.lifespan_context(app):
            await wait_for_runs(3)
        stopped_at = len(runs)
        await asyncio.sleep(0.05)
        return stopped_at

    monkeypatch.setattr(main, "configure_logging", lambda: None)  # it would replace caplog
    monkeypatch.setattr(scheduler, "_run_once", run_once)
    monkeypatch.setattr(scheduler, "INTERVAL_SECONDS", 0.01)
    assert asyncio.run(serve(main.app_factory())) == len(runs)
    [error] = [
        r
        for r in caplog.records
        if r.name == "clinicflow_api.reminders.scheduler" and r.levelname == "ERROR"
    ]
    assert error.__dict__["meta"]["error_type"] == "RuntimeError"
    assert "never logged" not in caplog.text


def test_the_app_without_a_server_does_not_start_the_scheduler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runs: list[int] = []
    monkeypatch.setattr(scheduler, "_run_once", lambda _stop: runs.append(1))
    with TestClient(main.create_app()) as client:
        client.get("/health")
    assert runs == []


def test_req_04_the_interval_leaves_time_to_send_within_a_minute() -> None:
    assert scheduler.INTERVAL_SECONDS <= 30
