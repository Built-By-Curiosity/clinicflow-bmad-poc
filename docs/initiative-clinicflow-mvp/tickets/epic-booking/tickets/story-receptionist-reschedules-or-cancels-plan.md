---
title: "CLIN-5: Receptionist reschedules or cancels"
type: feature
ticket: '2'
created: '2026-12-30'
status: built
baseline_revision: '4810b9702eb58b7a5cac61c76e60e150e3fb643d'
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

**Traces:** E04-REQ-08, E04-REQ-09, E04-REQ-10, E04-REQ-14, E04-REQ-15, E04-REQ-16, E04-REQ-17, E04-REQ-18, E04-REQ-19, E04-REQ-20, INV-1, INV-2, INV-3, INV-5, INV-6, INV-8, OKR-3

**Problem:** A booking cannot be moved or cancelled, so a mistake or a caller's change blocks the slot for good.

**Approach:** Add a reschedule and a cancel route that reuse the booking's checks, locks and audit, and a screen to find an appointment and change it.

## Boundaries & Constraints

**Always:**
- INV-1 (no doctor clash), INV-2 (no patient clash), INV-3 (inside availability), INV-5 (role scope), INV-6 (one audit entry per change), INV-8 (invalid request → no data change).
- RECEPTIONIST and ADMIN may change appointments; a reschedule may change the start, the length and the doctor, never the patient (owner, Gate 4).
- Late means strictly less than 24 elapsed hours before the start; only a cancellation can be late.
- The cancellation reason may hold patient details: it is stored on the appointment, never in the audit entry or a log.
- Booking behaviour from CLIN-4 does not change.
- Appointments are found on a plain page listing one clinic-local date for all doctors, `GET /appointments?date=`, RECEPTIONIST and ADMIN only (owner, 2026-12-30).
- An appointment that has started can be neither rescheduled nor cancelled (owner, 2026-12-30).

**Never:** undoing a cancellation; "arrived" or "no-show" (OQ-1); role day views, free slots or counts (E05); real reminders (E06); patient search (E02).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E04-REQ-14, E04-REQ-15 | Move into own old slot | 30 min at 09:00 moved to 09:15 | 200, starts 09:15 | — |
| E04-REQ-14 | Change doctor and length | Same start, other doctor, 15 → 30 min | 200 | — |
| E04-REQ-14, INV-1, INV-2 | Clash | Slot of the doctor's or patient's other booking | Original unchanged | 409 "doctor busy" / "patient busy" |
| E04-REQ-14, INV-3 | Bad time | Sunday; in the past; off the grid | Original unchanged | 409 with reason; 422 off the grid |
| E04-REQ-14 | Swap at the same moment | Two appointments moved into each other's slot, 20 rounds | No overlap, never a 500 | 409 |
| E04-REQ-14 | Nothing different | Same start, length and doctor | Unchanged, no audit entry | 409 "no change" |
| E04-REQ-16 | No reason | Missing, empty or blank reason | Still booked | 422 |
| E04-REQ-17 | Cancel | Reason given | Status `cancelled`; the slot can be booked again | — |
| E04-REQ-17 | Already cancelled | Cancel or reschedule it | Unchanged | 409 "already cancelled" |
| E04-REQ-14, E04-REQ-17 | Already started | Start is now or earlier | Unchanged | 409 "already started" |
| E04-REQ-20 | Find | A clinic-local date | That day's booked and cancelled appointments in time order, with patient, doctor, reason and late flag; none from the neighbouring days | 422 for a bad date |
| E04-REQ-18 | Late flag | 23 h 59 min before; exactly 24 h; 24 h 1 min | true; false; false | — |
| E04-REQ-19 | Late reschedule | 1 h before the start | No late flag | — |
| E04-REQ-08, INV-6 | Audit | One reschedule, one cancel, one refusal | One entry each with the changed field names; none for the refusal | — |
| E04-REQ-09, E04-REQ-10 | Reminders | Reschedule; cancel | Planning called on reschedule, cancelling on cancel, once each | — |
| INV-5 | Wrong role | DOCTOR on every new route | Refused | 403 |
| INV-8 | Unknown | Unknown appointment id; unknown or disabled new doctor | No change | 404 |
| E04-REQ-20 | Screen | Reschedule, clash, cancel | Result or refusal reason shown; a late cancellation marked late | Reason shown |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/appointments/service.py` -- `book`: share its past, hours, lock, flush and audit steps; `_flush_or_refuse` maps the constraints
- `apps/api/src/clinicflow_api/appointments/{models,schemas,routes}.py` -- `AuditAction`, `_on_the_grid`, `require_front_desk`: reuse
- `apps/api/src/clinicflow_api/reminders/service.py` -- add the no-op `cancel_for_appointment` (AD-10)
- `apps/api/src/clinicflow_api/auth/service.py`, `patients/service.py` -- names by id for the list; `GET /doctors` leaves out disabled doctors
- `apps/api/tests/test_booking.py` -- `Desk` and `committed_desk`: share; one test stores a cancelled row without a reason
- `apps/web/src/pages/BookingPage.tsx` -- share the doctor, date, time and length fields and the refusal text
- `apps/web/src/clinicTime.ts` -- needs the reverse: an instant to clinic date and time

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/` -- third revision: `cancel_reason`, `cancelled_late`; a CHECK that exactly the cancelled rows have a reason
- [x] `apps/api/src/clinicflow_api/appointments/`, `reminders/service.py` -- reschedule, cancel, find
- [x] `apps/api/tests/` -- every matrix row; the swap race on real connections
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- find, reschedule and cancel
- [x] `apps/web/e2e/` -- move into the own old slot, clash, cancel without and with a reason; updated menus
- [x] `docs/` -- architecture contract, activity, metrics; mark CLIN-4 done

**Acceptance Criteria:**
- E04-REQ-20: WHEN a change succeeds, the web app shall show the new state without a reload.
- E04-REQ-17: The web app shall keep a cancelled appointment visible, with its reason.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- `book` and `reschedule` share one slot check (`_lock_and_check_slot`); the booking tests pass unchanged apart from the two new response fields.
- An extra race was tested: cancelling and moving the same appointment at the same moment.
- The browser test for the late label uses stand-in API answers, because a real late cancellation needs an open slot within 24 hours. The 24-hour rule itself is tested in the API.
- `GET /appointments` returns the patient's and doctor's names, disabled doctors included, so the page needs no patient list.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 1 high, 3 medium, 4 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | Swapping two doctors' appointments at once can deadlock (500) | high | patch | Reproduced: 4 of 400 forced swaps. No clash got through. A move now locks both doctors; test added that fails without it |
| 2 | On-time cancellation lists the late flag as changed | low | patch | Listed only when it is set |
| 3 | List stays old after a refused or unconfirmed change | medium | patch | It now reloads after every attempt |
| 4 | Form can start from outdated values and undo a change | medium | patch | Opening it reloads the list and refreshes the form. A change made while the form is already open is still overwritten: deferred |
| 5 | Closing a form during its request loses the result | medium | patch | The message moved to the page, and the controls are disabled while a request runs |
| 6 | Booking messages changed | low | patch | Hint restored. The advice after an unconfirmed booking now points to the new Appointments page, on purpose |
| 7 | Some matrix details untested | low | patch | Tests added: late flag in the list, disabled new doctor, reason not logged |
| 8 | Owner decisions missing from PRD and architecture | low | patch | Added |

## Design Notes

- **Lock order:** appointment, then the old and new doctor in id order, then patient. Booking takes doctor and patient in the same order, so the three actions cannot deadlock.
- **Own slot:** the exclusion constraints compare a row with other rows only, so an update needs no special case.
- **Routes:** `POST /appointments/{id}/reschedule` and `/cancel`, like CLIN-3's `/disable`.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `alembic check` -- expected: no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
