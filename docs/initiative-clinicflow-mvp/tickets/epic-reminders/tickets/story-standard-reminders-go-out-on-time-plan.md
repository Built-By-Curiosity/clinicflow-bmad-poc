---
title: "CLIN-10: Standard reminders go out on time"
type: feature
ticket: '1'
created: '2026-12-30'
status: built
baseline_revision: '3cc0ada8b8100217693f8555abe74d51a80fdfcb'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E06-REQ-01, E06-REQ-02, E06-REQ-03, E06-REQ-04, E06-REQ-05, INV-7; basic E06-REQ-08, E06-REQ-09, E06-REQ-10 (owner, 2026-12-30)

**Problem:** Booking already calls the reminders service, but it does nothing, so no patient is reminded.

**Approach:** Store planned reminders in the booking's transaction. A background task in the API sends the due ones through a mock sender and records each send.

## Boundaries & Constraints

**Always:**
- INV-7: the sender's log and every other log hold ids, channel and time only.
- Booking calls `plan_for_appointment(db, appointment_id)` and `cancel_for_appointment(db, appointment_id)` as today; booking results do not change.
- Due time is the start minus exactly 24 elapsed hours (AD-5).
- A reschedule replaces queued reminders, a cancellation cancels them, and a patient without email gets SMS only (owner, 2026-12-30: brought forward from CLIN-11).
- A reminder that is overdue because the API was off is sent late while the appointment has not started; after that it is marked cancelled (owner, 2026-12-30).

**Never:** a real email or SMS provider; message texts or recipients in the mock; consent or opt-out; a reminders screen. Left for CLIN-11: reminders for bookings under 24 h ahead, proof of at most one send across restarts and two schedulers, and the scenario of 30 appointments.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E06-REQ-01 | Standard booking | Monday 09:00, book Thursday 10:00 | Email and SMS queued, due Wednesday 10:00 | — |
| E06-REQ-01 | Exactly 24 h ahead | Book for the same time tomorrow | Both queued, due now | — |
| E06-REQ-01 | Clock change | The change falls inside the 24 h | Due exactly 24 elapsed hours before | — |
| E06-REQ-01 | Under 24 h ahead | Book 10 h ahead | None queued until CLIN-11 | — |
| E06-REQ-02, 03, 04 | Due | Clock at the due time, or 30 s after | Both sent once, sent time within 60 s of due | — |
| E06-REQ-04 | Not yet due | One second before | Nothing sent | — |
| E06-REQ-05, INV-7 | Sender log | After a send | Appointment id, channel and send time only | — |
| E06-REQ-08 | No email | Patient without email | SMS only | — |
| E06-REQ-09 | Reschedule | Queued, then moved | Old rows cancelled, new rows due 24 h before the new start; sent rows stay | — |
| E06-REQ-10 | Cancel | Queued, then cancelled | Rows cancelled, nothing sent | — |
| — | API was off | Overdue, appointment ahead / started | Sent late / marked cancelled | — |
| — | Failure | The sender or the database fails | The reminder stays queued and is tried again | Error type and place logged; the task keeps running |
| E05-REQ-07 | Count | ADMIN's day | The real number queued for that day's appointments | — |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/reminders/service.py` -- the three stubs to fill
- `apps/api/src/clinicflow_api/appointments/service.py` -- calls them after the audit entry is added; not changed
- `apps/api/src/clinicflow_api/main.py` -- `app_factory()` is the server's entry point; `create_app()` is what the tests use
- `apps/api/src/clinicflow_api/core/clock.py` -- the injectable clock
- `apps/api/tests/conftest.py` -- fake clock, `desk`, suite-wide log check
- `apps/api/tests/test_dashboard.py`, `apps/web/e2e/my-day.spec.ts` -- expect 0 reminders today

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/0007_reminders.py`, `reminders/models.py` -- the `reminders` table
- [x] `apps/api/src/clinicflow_api/reminders/service.py` -- plan, replace, cancel, count, send what is due
- [x] `apps/api/src/clinicflow_api/reminders/{sender,scheduler}.py`, `main.py` -- mock sender; the task that runs every 30 s
- [x] `apps/api/tests/test_reminders.py` -- every matrix row, on real Postgres with the fake clock
- [x] `apps/api/tests/test_dashboard.py`, `apps/web/e2e/my-day.spec.ts` -- real counts
- [x] `docs/` -- architecture, both reminder stories (what moved), activity, metrics; mark CLIN-9 done

**Acceptance Criteria:**
- E06-REQ-02: WHEN the API server starts, the scheduler shall start with it, and stop with it.
- WHEN a booking is refused or rolled back, no reminder shall remain.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- The code that logs an error's type and place moved from `main.py` to `core/logging.py`, because the scheduler needs it too.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 0 high, 2 medium, 3 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | No automated test runs the scheduler's real job | medium | patch | A test on committed data runs it and checks the row and the sender's log |
| 2 | The lock and the check before sending are untested, as is a failure after planning | medium | patch | Three tests added: cancelled during the run, cancellation not yet saved, booking that fails after planning |
| 3 | Changing only the doctor or the length drops a reminder that is due but not yet sent | low | patch | Queued reminders stay when their due time does not change; test added |
| 4 | A run in progress goes on after the server is told to stop | low | patch | The run stops after the current reminder; test added |
| 5 | Placeholders in the docs; `prd.md` wrongly listed as updated | low | patch | Corrected |

Noted for CLIN-11: a crash between sending and saving would send that reminder twice.

## Design Notes

- **Database change:** one new table, `reminders`: appointment, channel, due time, status (queued, sent, cancelled) and sent time. The database allows one queued reminder per appointment and channel.
- **"Booked how far ahead":** the calls carry no time, so the planner uses the time in the audit entry that the same transaction has just written. The calls stay as they are.
- **Scheduler:** it starts in the server's entry point only, so tests and the type export never send anything by themselves. Each reminder is locked with `FOR UPDATE SKIP LOCKED`, sent and saved in its own transaction, so a cancellation at the same moment either wins or comes after the send.
- **Mock sender:** it writes one log line per message with ids, channel and time.
- **Existing appointments:** those booked before this story get no reminders, unless they are rescheduled. Only synthetic data is affected.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `alembic check`, and upgrade / downgrade / upgrade on the test database -- expected: no pending changes, no errors
- `npm run api-types` -- expected: no drift
- `npm run e2e` -- expected: all pass
- Start the API and look at its log -- expected: the scheduler runs, and no patient fields
