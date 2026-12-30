---
title: "CLIN-9: Each role opens on its own day"
type: feature
ticket: '1'
created: '2026-12-30'
status: built
baseline_revision: '4f3379e48e5df3a67571dff510321d3b792660bc'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E05-REQ-01, E05-REQ-02, E05-REQ-03, E05-REQ-04, E05-REQ-05, E05-REQ-06, E05-REQ-07, E05-REQ-08, INV-5, INV-7

**Problem:** After login everyone lands on an empty Home page. The front desk cannot see free times, and doctors cannot see their appointments at all.

**Approach:** Replace Home with the role's day: the appointments page with free slots for the front desk, the same plus counts for the ADMIN, and an own list for doctors.

## Boundaries & Constraints

**Always:**
- INV-5 (role scope), INV-7 (no patient fields in logs).
- The new `dashboard` module only reads; booking, availability and audit do not change.
- "Today" is the clinic-local date, from the API's clock when no date is asked for.
- Free slots follow the booking rules: inside the doctor's hours, outside time off, not overlapping a booked appointment, not in the past.
- The reason for visit is the one given at registration, and is labelled so (owner, 2026-12-30).
- Counts are of the appointments scheduled for the day, whenever they were booked or cancelled (owner, 2026-12-30).
- Reminders queued reads 0 through the reminders service until E06 (owner, Gate 4).

**Never:** reports, exports or charts; a reason per booking; "arrived" or "no-show"; other intake answers for doctors; real reminders (E06).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E05-REQ-01, E05-REQ-06 | Landing | RECEPTIONIST or ADMIN logs in | Today's appointments of all doctors | — |
| E05-REQ-02 | Free slots | Hours 08:00–17:00, booked 09:00–09:30 | 09:00 and 09:15 missing; 08:45 and 09:30 present; last 16:45 | — |
| E05-REQ-02 | Not free | Time off, a lunch gap, a past start, no hours | Missing; a doctor without any is listed as having none | — |
| E05-REQ-02 | Free again | A cancelled appointment | Its start is present | — |
| E05-REQ-03 | Quick actions | Pick a free slot, find the patient, book; reschedule; cancel | Works for the shown day; the list and free slots follow | Refusal shown |
| E05-REQ-04 | Doctor's day | A doctor logs in | Only their booked appointments, in time order, with patient, visit type and registration reason | A patient without intake: no reason |
| E05-REQ-05, INV-5 | Another's day | A doctor asks for a colleague's day | Refused | 403 |
| E05-REQ-07 | Counts | 5 still booked and 2 cancelled, 1 of them late; others on the next day | 5 / 2 / 1 / 0 | — |
| E05-REQ-08 | Late evening | 23:30 clinic time, next day in UTC, no date given | The clinic-local date's appointments | — |
| INV-5 | Wrong role | Counts for a RECEPTIONIST; free slots for a DOCTOR; a doctor's day for a RECEPTIONIST | Refused | 403 |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/availability/service.py` -- `availability_of()` and `Availability.allows`: reuse for free slots
- `apps/api/src/clinicflow_api/appointments/service.py` -- `list_day()`: the day's appointments with names; `appointments/schemas.py` has `ClinicDate`
- `apps/api/src/clinicflow_api/core/clinic_time.py` -- `clinic_day`, `clinic_today`
- `apps/api/src/clinicflow_api/{patients,reminders}/service.py` -- add the reasons by patient, and the queued count that returns 0
- `apps/web/src/pages/index.tsx`, `StaffArea.tsx`, `App.tsx` -- `HOME` is the landing page and the fallback for unknown addresses
- `apps/web/src/pages/AppointmentsPage.tsx` -- add free slots and counts
- `apps/web/src/pages/BookingPage.tsx` -- its three steps must accept a slot that is already chosen
- `apps/web/e2e/login.spec.ts` and others -- expect "Home" in the menu

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/src/clinicflow_api/dashboard/` -- free slots, a doctor's day, daily counts
- [x] `apps/api/src/clinicflow_api/{patients,reminders}/service.py` -- the two small reads
- [x] `apps/api/tests/` -- every matrix row that the API decides
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- the landing page per role, free slots that start a booking, counts, the doctor's day
- [x] `apps/web/e2e/` -- each role's landing page; book from a free slot and cancel from the list; updated menus
- [x] `docs/` -- architecture, activity, metrics; mark CLIN-8 done

**Acceptance Criteria:**
- E05-REQ-03: WHEN a booking starts from a free slot, the web app shall keep that doctor, date and time through the patient search or registration.
- E05-REQ-06: The ADMIN's page shall offer the same quick actions as the front desk's.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- An API test books every free slot it is offered, so the slots and the booking rules cannot drift apart unnoticed.
- The browser test moves the browser's clock to a future Tuesday. The API's clock cannot be moved, so for the doctor's day the test adds that date to the request. The clock is set to late evening, when the date is already the next one in UTC and in the browser's time zone.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 0 high, 3 medium, 5 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | One failed request for free times or counts hides the whole day | medium | patch | Each has its own message and the list stays; browser test added |
| 2 | A new patient's visit drops from 30 to 15 minutes when another free time is picked | medium | patch | The patient is kept, and named on the day page, until booked or dropped; browser test added |
| 3 | The browser test would pass with the wrong "today"; only one doctor's row was checked | medium | patch | The clock is now at 04:00 UTC the next day; three doctors are booked and checked |
| 4 | The picked time is offered again after it was booked | low | patch | It is dropped after the booking, and shown only until the form is |
| 5 | Old free times stay clickable after going back to the day | low | patch | They are hidden until the reload is done |
| 6 | The Appointments menu link does nothing during a booking | low | patch | The current page's link opens it afresh; browser test added. The browser's Back button still leaves the page |
| 7 | On the night the clocks go back, the repeated 01:00 to 01:45 starts book the first ones | low | defer | API tests added for both clock-change days; the form's limit is in `deferred-work.md` |
| 8 | Placeholders in the docs | low | patch | Filled in |

## Design Notes

- **No database change.**
- **One page for the day:** the Appointments page becomes the landing page of the front desk and the ADMIN, so there is no second, similar list. The empty Home item goes.
- **Shown day:** free slots and counts follow the day picked on the page, and open on today.
- **30-minute visits:** a free slot is a free 15-minute start (E05-REQ-02), so a 30-minute visit can still be refused.
- **Direct links:** someone who opens a page's own address, or whose session expired, returns to that page after login. Everyone else lands on their day.
- **Doctor's list:** cancelled appointments are left out, because the doctor has nothing to do for them.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `alembic check` -- expected: no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
