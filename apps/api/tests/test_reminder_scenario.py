"""OKR-3: a scripted week of 30 appointments, scored by the mock sender's log (E06-REQ-12, 13)."""

import random
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import pytest
from conftest import AsStaff, Desk, FakeClock, clinic
from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role
from clinicflow_api.db import get_engine
from clinicflow_api.patients.models import Patient
from clinicflow_api.reminders.models import Channel, Reminder, ReminderStatus
from clinicflow_api.reminders.sender import MockSender
from clinicflow_api.reminders.service import send_due
from clinicflow_api.seed import INTAKES

pytestmark = pytest.mark.db

DAYS = dict(zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat"), range(5, 11), strict=True))


def at(when: str) -> datetime:
    """'Mon 08:00' in the clinic's week of 2026-01-05."""
    day, time = when.split()
    return clinic(f"2026-01-{DAYS[day]:02}", time)


@dataclass
class Change:
    """A cancellation, unless it names a new start, doctor or length."""

    when: str
    start: str | None = None
    doctor: str | None = None
    length: int | None = None

    @property
    def is_cancellation(self) -> bool:
        return (self.start, self.doctor, self.length) == (None, None, None)


@dataclass
class Visit:
    booked: str
    start: str
    due: list[str]  # when its reminders must go out, worked out by hand
    changes: list[Change] = field(default_factory=list)


# Patient A has an email address, so each reminder is an email and an SMS. Dr. Rahman.
WITH_EMAIL = [
    # A day or more ahead: 24 hours before.
    Visit("Mon 08:00", "Thu 10:00", ["Wed 10:00"]),
    Visit("Mon 08:00", "Fri 09:00", ["Thu 09:00"]),
    Visit("Mon 08:00", "Tue 08:00", ["Mon 08:00"]),  # exactly 24 hours
    # Short notice: 2 hours before.
    Visit("Mon 08:30", "Tue 08:15", ["Tue 06:15"]),  # 23 h 45 min
    Visit("Mon 08:00", "Mon 10:00", ["Mon 08:00"]),  # exactly 2 hours
    Visit("Mon 09:00", "Mon 15:00", ["Mon 13:00"]),
    Visit("Mon 22:00", "Tue 09:00", ["Tue 07:00"]),
    # Under 2 hours: none.
    Visit("Mon 08:00", "Mon 09:45", []),
    Visit("Mon 09:00", "Mon 10:30", []),
    # Moved: later, closer, too close, and after the first reminder went out.
    Visit("Mon 08:00", "Thu 11:00", ["Thu 11:00"], [Change("Mon 12:00", start="Fri 11:00")]),
    Visit("Mon 08:00", "Thu 12:00", ["Wed 13:00"], [Change("Wed 10:00", start="Wed 15:00")]),
    Visit("Mon 08:00", "Thu 13:00", [], [Change("Wed 09:00", start="Wed 10:00")]),
    Visit(
        "Mon 08:00",
        "Wed 11:00",
        ["Tue 11:00", "Thu 14:00"],
        [Change("Tue 15:00", start="Fri 14:00")],
    ),
    # Another doctor or length, but the same start: no second reminder.
    Visit("Mon 08:00", "Wed 12:00", ["Tue 12:00"], [Change("Tue 09:00", doctor="becker")]),
    Visit("Mon 08:00", "Wed 13:00", ["Tue 13:00"], [Change("Tue 16:00", doctor="becker")]),
    Visit("Mon 08:00", "Wed 14:00", ["Tue 14:00"], [Change("Wed 08:00", length=30)]),
    # Cancelled before and after the reminder.
    Visit("Mon 08:00", "Thu 15:00", [], [Change("Tue 10:00")]),
    Visit("Mon 08:00", "Wed 16:00", ["Tue 16:00"], [Change("Wed 09:00")]),
    Visit("Mon 10:00", "Mon 16:00", [], [Change("Mon 13:30")]),
    Visit(
        "Mon 08:00", "Thu 16:00", [], [Change("Mon 09:00", start="Fri 16:00"), Change("Wed 08:00")]
    ),
]
# Patient B has none: an SMS only. Dr. Becker.
WITHOUT_EMAIL = [
    Visit("Mon 08:00", "Thu 10:00", ["Wed 10:00"]),
    Visit("Mon 08:00", "Sat 10:00", ["Fri 10:00"]),
    Visit("Mon 08:00", "Tue 10:00", ["Mon 10:00"]),
    Visit("Mon 11:00", "Mon 16:30", ["Mon 14:30"]),
    Visit("Mon 15:30", "Mon 16:45", []),
    Visit(
        "Mon 08:00",
        "Fri 10:00",
        ["Thu 10:00", "Fri 10:00"],
        [Change("Thu 16:00", start="Fri 12:00")],
    ),
    Visit("Mon 08:00", "Fri 11:00", ["Thu 11:00"], [Change("Fri 08:00")]),
    Visit("Mon 08:00", "Thu 12:00", ["Wed 12:15"], [Change("Mon 16:00", start="Thu 12:15")]),
    Visit("Thu 08:00", "Fri 08:00", ["Thu 08:00"]),
    Visit("Thu 10:00", "Fri 08:30", ["Fri 06:30"]),
]
VISITS = WITH_EMAIL + WITHOUT_EMAIL
MESSAGES = 2 * sum(len(v.due) for v in WITH_EMAIL) + sum(len(v.due) for v in WITHOUT_EMAIL)

INTERVAL = timedelta(seconds=30)
FIRST_RUN = at("Mon 08:00") + timedelta(seconds=10)


def scheduler_runs() -> list[datetime]:
    """The scheduler's 30-second runs around every moment that matters, and one every hour.

    The runs in between have nothing to do; a wrongly timed reminder shows up within the hour.
    """
    moments = {at("Mon 08:00") + timedelta(hours=n) for n in range(5 * 24 + 4)}
    for visit in VISITS:
        moments |= {at(w) for w in (visit.booked, *visit.due, *(c.when for c in visit.changes))}
    before = {(moment - FIRST_RUN) // INTERVAL for moment in moments}
    numbers = {n + k for n in before for k in range(3) if n + k >= 0}
    return [FIRST_RUN + n * INTERVAL for n in sorted(numbers)]


class CrashError(BaseException):
    """The process dies here: not an Exception, so nothing in the scheduler can handle it."""


class Log(MockSender):
    """The mock sender, whose process dies right after it accepted message number `crash_after`."""

    def __init__(self, crash_after: int | None) -> None:
        self.sent: list[tuple[int, str, datetime]] = []
        self.crash_after = crash_after

    def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
        super().send(appointment_id, channel, at)
        self.sent.append((appointment_id, channel.value, at))
        if len(self.sent) == self.crash_after:
            raise CrashError


@dataclass
class Score:
    correct: int
    ghosts: int
    duplicates: int


def play(desk: Desk, as_staff: AsStaff, clock: FakeClock, sender: Log) -> list[int]:
    """Run the week and return the id of each visit's appointment."""
    with Session(get_engine()) as db:
        db.get_one(Patient, desk.patient_a).email = INTAKES[0][0]
        db.commit()
    ids: dict[int, int] = {}
    doctors = {"rahman": desk.rahman, "becker": desk.becker}

    def book(number: int, visit: Visit) -> None:
        with_email = number < len(WITH_EMAIL)
        res = desk.book(
            starts_at=at(visit.start),
            patient_id=desk.patient_a if with_email else desk.patient_b,
            doctor_id=desk.rahman if with_email else desk.becker,
        )
        assert res.status_code == 201, (visit, res.json())
        ids[number] = res.json()["id"]
        bodies[number] = {
            "doctor_id": res.json()["doctor_id"],
            "starts_at": at(visit.start),
            "length_minutes": 15,
        }

    def change(number: int, change: Change) -> None:
        if change.is_cancellation:
            res = desk.post(f"/{ids[number]}/cancel", {"reason": "caller is away"})
        else:
            if change.start:
                bodies[number]["starts_at"] = at(change.start)
            if change.doctor:
                bodies[number]["doctor_id"] = doctors[change.doctor]
            if change.length:
                bodies[number]["length_minutes"] = change.length
            res = desk.post(f"/{ids[number]}/reschedule", bodies[number])
        assert res.status_code == 200, (change, res.json())

    bodies: dict[int, dict[str, Any]] = {}
    calls = [(at(v.booked), n, book, v) for n, v in enumerate(VISITS)]
    calls += [(at(c.when), n, change, c) for n, v in enumerate(VISITS) for c in v.changes]
    calls.sort(key=lambda call: call[0])
    runs = scheduler_runs()
    db = Session(get_engine())
    try:
        while calls or runs:
            if calls and (not runs or calls[0][0] <= runs[0]):
                clock.now, number, act, what = calls.pop(0)
                desk.header = as_staff(desk.actor_id, Role.RECEPTIONIST)  # tokens expire
                act(number, what)
                continue
            clock.now = runs.pop(0)
            try:
                send_due(db, sender, clock)
            except CrashError:  # the next run is that of a new process
                db.close()
                db = Session(get_engine())
    finally:
        db.close()
    return [ids[n] for n in range(len(VISITS))]


def score(ids: list[int], sent: list[tuple[int, str, datetime]]) -> Score:
    correct = ghosts = duplicates = 0
    for number, (id_, visit) in enumerate(zip(ids, VISITS, strict=True)):
        channels = ["email", "sms"] if number < len(WITH_EMAIL) else ["sms"]
        mine = sorted((channel, when) for i, channel, when in sent if i == id_)
        wanted = sorted((channel, at(due)) for channel in channels for due in visit.due)
        correct += [c for c, _ in mine] == [c for c, _ in wanted] and all(
            due <= when <= due + timedelta(seconds=60)
            for (_, when), (_, due) in zip(mine, wanted, strict=True)
        )
        cancelled = [at(c.when) for c in visit.changes if c.is_cancellation]
        ghosts += sum(when >= cancelled_at for _, when in mine for cancelled_at in cancelled)
        extra = Counter(c for c, _ in mine) - Counter(c for c, _ in wanted)
        duplicates += extra.total()
    return Score(correct, ghosts, duplicates)


def saved_statuses() -> tuple[int, int]:
    """How many reminders the database holds as sent, and as still queued."""
    with Session(get_engine()) as db:
        saved = Counter(db.scalars(select(Reminder.status)))
    return saved[ReminderStatus.SENT], saved[ReminderStatus.QUEUED]


def test_req_12_and_13_every_appointment_is_reminded_or_skipped_correctly(
    committed_desk: Desk,
    as_staff: AsStaff,
    clock: FakeClock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sender = Log(crash_after=None)
    result = score(play(committed_desk, as_staff, clock, sender), sender.sent)
    with capsys.disabled():
        print(  # noqa: T201 - counts only, for the CI log
            f"\nOKR-3 scenario: {result.correct}/{len(VISITS)} appointments correct, "
            f"{result.ghosts} ghost reminders, {result.duplicates} duplicates"
        )
    assert (len(VISITS), len(sender.sent)) == (30, MESSAGES)
    assert result == Score(correct=30, ghosts=0, duplicates=0)
    assert saved_statuses() == (MESSAGES, 0)


@pytest.mark.parametrize(
    "crash_after",
    random.Random(0).sample(range(1, MESSAGES + 1), 10),  # noqa: S311
)
def test_req_11_the_score_survives_a_restart_at_a_random_step(
    committed_desk: Desk, as_staff: AsStaff, clock: FakeClock, crash_after: int
) -> None:
    sender = Log(crash_after)
    result = score(play(committed_desk, as_staff, clock, sender), sender.sent)
    assert result == Score(correct=30, ghosts=0, duplicates=0)
    # The one that was cut off is not recorded as sent, and nothing else is left behind.
    assert saved_statuses() == (MESSAGES - 1, 0)


def test_the_score_sees_wrong_late_ghost_and_repeated_reminders() -> None:
    ids = list(range(len(VISITS)))
    right = [
        (n, channel, at(due))
        for n, visit in enumerate(VISITS)
        for channel in (["email", "sms"] if n < len(WITH_EMAIL) else ["sms"])
        for due in visit.due
    ]
    assert score(ids, right) == Score(30, 0, 0)
    assert score(ids, right[1:]) == Score(29, 0, 0)
    n, channel, when = right[0]
    late = (n, channel, when + timedelta(seconds=61))
    assert score(ids, [late, *right[1:]]) == Score(29, 0, 0)
    assert score(ids, [*right, right[0]]) == Score(29, 0, 1)
    ghost = next(n for n, v in enumerate(VISITS) if v.changes and v.changes[-1].is_cancellation)
    assert score(ids, [*right, (ghost, "sms", at("Wed 15:00"))]) == Score(29, 1, 1)
