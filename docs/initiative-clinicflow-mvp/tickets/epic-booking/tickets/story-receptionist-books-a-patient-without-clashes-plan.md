---
title: "CLIN-4: Receptionist books a patient without clashes"
type: feature
ticket: '1'
created: '2026-12-29'
status: built
baseline_revision: 'e6f0b691823cce5232889e970a3aa2e303199a81'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07, E04-REQ-08, E04-REQ-09, E04-REQ-11, E04-REQ-12, E04-REQ-13, INV-1, INV-2, INV-3, INV-5, INV-6, INV-7, INV-8, INV-10, OKR-1, OKR-3

**Problem:** Staff can log in but cannot book, and clash-free booking is the one thing v1 must get right (D-13).

**Approach:** Store appointments under two PostgreSQL exclusion constraints, add one booking route with its audit entry in the same transaction, and a plain booking screen on 20 seeded patients.

## Boundaries & Constraints

**Always:**
- INV-1 (no doctor clash), INV-2 (no patient clash), INV-3 (inside availability), INV-5 (role scope), INV-6 (one audit entry per create), INV-7 (no patient fields in logs), INV-8 (invalid request → no data change), INV-10 (fictional people only).
- The database constraint is the guard; application checks and locks only make the answer friendlier.
- RECEPTIONIST and ADMIN may book (owner, Gate 4); DOCTOR may not.
- Availability is the clinic opening hours, and the reminder functions do nothing, until E03 and E06 replace their bodies; the signatures stay.
- Times are stored in UTC, sent with an offset, and shown in clinic time.
- A start before now is refused (owner, 2026-12-29).
- A doctor is a staff user with role DOCTOR; there is no `doctors` table (owner, 2026-12-29).

**Never:** reschedule or cancel (2.2 / CLIN-5); patient search, registration or intake (E02); per-doctor hours (E03); a `reminders` table (E06); a day view of appointments (E05).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E04-REQ-01 | Book | Patient A, Dr. Rahman, Mon 09:00, 15 min | 201, status `booked` | — |
| E04-REQ-02 | Length | 20 min | No row | 422 |
| E04-REQ-03 | Grid | 09:10, or 09:00:30 | No row | 422 |
| E04-REQ-04 | Doctor busy | Overlapping booking, same doctor | No row; a touching 09:15 booking succeeds | 409 "doctor busy" |
| E04-REQ-05 | Patient busy | Overlapping booking, same patient, other doctor | No row | 409 "patient busy" |
| E04-REQ-06 | Simultaneous | Two clashing requests at once, 20 rounds, for doctor and for patient | Exactly one 201 and one 409, never a 500 | 409 |
| E04-REQ-07 | Outside hours | Sun 10:00; Mon 17:00; Mon 16:45 for 30 min; Sat 13:00; also across a clock change | No row | 409 "outside hours" |
| E04-REQ-07 | In the past | Start before now | No row | 409 "in the past" |
| E04-REQ-08, INV-6 | Audit | One booking, one refusal | One audit row with ids and field names only; none for the refusal | — |
| E04-REQ-09 | Reminders | Successful booking | Planning function called once with the appointment id | — |
| INV-5 | Wrong role | DOCTOR on booking, patient or doctor-list routes | Refused | 403 |
| INV-8 | Bad reference | Unknown patient; unknown, disabled or non-doctor staff id; time without offset | No row | 404 for ids, 422 for the time |
| E04-REQ-12 | Seed twice | Run seed twice | 20 patients | — |
| E04-REQ-13, INV-7 | Logs | Whole API test suite; an unexpected error holding a patient's name | No seeded name, phone or birth date in any log line | Test fails |
| E04-REQ-11 | Screen | Book, then clash | Booking shown in clinic time; then the refusal reason | Reason shown |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/auth/` -- reuse `require_roles`, `CurrentStaff`, `StaffUser.disabled`; doctors are staff with role DOCTOR
- `apps/api/src/clinicflow_api/main.py` -- **log leak, reproduced:** the `Exception` handler logs the type only, but Starlette then re-raises and uvicorn prints the full message and traceback
- `apps/api/migrations/env.py` -- register each module's models; `fileConfig` disables existing loggers, which would blind the log check
- `apps/api/src/clinicflow_api/core/{clock,config}.py` -- reuse `ClockDep`; add `CLINIC_TZ`
- `apps/api/src/clinicflow_api/seed.py` -- extend, do not fork (AD-12); staff part unchanged
- `apps/api/tests/conftest.py` -- `api`, `auth_header`, `make_staff`, `clock` (Mon 2026-01-05 08:00 clinic time); its single rolled-back connection cannot show a race
- `apps/web/src/pages/index.tsx` -- add the screen to `PAGES`; `apps/web/src/api/client.ts` -- `ApiError` carries only a status today
- `apps/web/e2e/login.spec.ts` -- menu expectations change for ADMIN and RECEPTIONIST

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/src/clinicflow_api/patients/`, `availability/`, `reminders/`, `appointments/` -- modules per the architecture; `GET /patients`, `GET /doctors`, `POST /appointments`
- [x] `apps/api/migrations/` -- second revision: `btree_gist`, `patients`, `appointments` with both exclusion constraints, `audit_entries`; keep loggers enabled
- [x] `apps/api/src/clinicflow_api/main.py`, `db.py` -- routers; stop error text reaching the server log
- [x] `apps/api/src/clinicflow_api/seed.py`, `core/config.py`, `.env.example` -- 20 patients; `CLINIC_TZ`
- [x] `apps/api/tests/` -- every matrix row; the constraints alone, without the service; the race on real connections; a suite-wide log check with a test proving that it catches a leak
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- booking screen, clinic-time conversion, refusal reasons
- [x] `apps/web/e2e/` -- book, clash for doctor, clash for patient; updated menus
- [x] `docs/` -- architecture updates, README, activity, metrics; mark CLIN-2 and CLIN-3 done

**Acceptance Criteria:**
- E04-REQ-11: WHEN the browser is in another time zone, the web app shall still take and show clinic time.
- INV-1, INV-2: IF a clashing row is written without the booking service, THEN the database shall refuse it.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for CLIN-2 and CLIN-3.
- Checked that the locks matter: with them switched off, the simultaneous-booking test fails with a 500 (deadlock). No double booking gets through either way.
- SQLAlchemy no longer adds the values to its error messages, but PostgreSQL's DETAIL line can still hold a row, so the text of a database error must never be logged. The unexpected-error log line gained the file and line, since the traceback is no longer printed.
- The ADMIN lock from CLIN-3 now uses the weaker lock mode, so a booking's audit entry cannot deadlock with an ADMIN disabling that doctor.
- The web app reads the same `CLINIC_TZ` setting as the API.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 3 medium, 2 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | Log check misses a birth date inside a dict or tuple | medium | patch | Such a date is logged as `datetime.date(...)`. Pattern and its own test extended |
| 2 | Note and test overstate what `hide_parameters` hides | low | patch | PostgreSQL's DETAIL line can hold a row. Requests are safe, since only the error type is logged. Comment, note and test name corrected |
| 3 | Logged place of a database error is always inside psycopg | medium | patch | Now the last step in our own code; test added |
| 4 | Screen says "Not booked" when the outcome is unknown | medium | patch | After a network or server failure it now says the booking may have been saved |
| 5 | Clinic time zone set in two places | low | patch | The web app now reads the API's `CLINIC_TZ` |

## Design Notes

- **Simultaneous bookings:** two inserts that clash can each wait for the other, and PostgreSQL then ends one with a deadlock error instead of a clash. Lock the doctor row, then the patient row, before inserting, so requests take turns; the constraints still decide.
- **Refusals that depend on state** (busy, outside hours, in the past) are 409 with a plain `detail` text; malformed input stays 422.
- **Patient columns:** `first_name`, `last_name`, `date_of_birth`, `phone`, because E02 searches by last name and may not rename columns.
- **E2E data:** each run books a far-future Monday chosen from the clock, because bookings cannot be removed yet.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `npm run db:seed` twice, `alembic check` -- expected: 20 patients, no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
