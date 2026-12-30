---
title: "CLIN-6: Receptionist finds or registers a patient with intake"
type: feature
ticket: '1'
created: '2026-12-30'
status: built
baseline_revision: '4711ffdfa0f81662ba451042c4cec1a62c7a1493'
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

**Traces:** E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-04, E02-REQ-05, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, INV-5, INV-7, INV-8, OKR-1, OKR-2

**Problem:** Only the 20 seeded patients can be booked, chosen from a list of everyone. A new caller cannot be registered, and their intake has no place.

**Approach:** Start booking with a patient search. When there is no match, register the patient with the full intake on one form, warn about a likely duplicate, and go on to booking.

## Boundaries & Constraints

**Always:**
- INV-5 (role scope: RECEPTIONIST and ADMIN), INV-7 (no patient fields in logs), INV-8 (invalid request → no data change).
- Search replaces the drop-down of all patients; the route that lists every patient is removed (owner, 2026-12-30).
- Search takes last name and date of birth together, or a phone number. Names match in full, ignoring case and extra spaces.
- Patient fields travel in the request body, never in a URL (AD-9).
- Required: first and last name, date of birth, phone, reason for visit, allergies, emergency contact name and phone. Optional: email, address, current medications, known conditions (D-11). The form follows this order.
- A duplicate warns and never blocks (D-10).
- Existing patient columns keep their names; clash rules and booking checks do not change.

**Never:** editing, merging or deleting patients; showing the stored intake (E05 shows the visit reason); fields beyond D-11; reminders (E06); patient login.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-01 | Name and birth date | " fenwick " + 1984-03-12 | That patient only | No match: empty list |
| E02-REQ-02 | Phone | "(312) 555-0101" for +13125550101; a phone shared by a family | Every patient with that number | No match: empty list |
| E02-REQ-01, E02-REQ-02 | Incomplete or mixed search | Name only; date only; nothing; name, date and phone | Refused | 422 |
| E02-REQ-03 | Register | All required fields, no optional ones; then all fields | 201; patient and intake stored | — |
| E02-REQ-04, INV-8 | Missing field | Each required field absent, then blank | Patient and intake counts unchanged | 422 |
| INV-8 | Bad value | Birth date in the future or before 1900; impossible phone; malformed email | Unchanged | 422 |
| E02-REQ-05 | No allergies | "none known" | 201 | — |
| E02-REQ-06 | Likely duplicate | Same first name, last name (any case) and birth date | No row; the matches are returned | 409 "possible duplicate" |
| E02-REQ-07 | Confirmed | Same request with confirmation | 201; two such patients | — |
| E02-REQ-06 | Same moment | Two equal registrations at once | One created, one warned | 409 |
| INV-5 | Wrong role | DOCTOR on search and register | Refused | 403 |
| INV-7 | Logs | Search, register, refusal and warning | No patient or intake value in any log | — |
| E02-REQ-08 | Screen | Find a patient and pick them; register one | Booking opens for that patient; booking works | Refusal shown, typed values kept |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/patients/` -- owns the table; `GET /patients` and `list_patients` go; `lock_patient` and `patient_names` stay as they are
- `apps/api/src/clinicflow_api/auth/schemas.py` -- text and email rules (NUL refused): share, don't copy
- `apps/api/src/clinicflow_api/core/clinic_time.py` -- clinic-local "today" for the birth date check
- `apps/api/src/clinicflow_api/seed.py` -- `seed_patients` is idempotent; add intake where a seeded patient has none
- `apps/api/tests/conftest.py` -- the log check reads `PATIENTS`: extend it to the intake values and email
- `apps/api/tests/{test_logs,test_booking}.py` -- use `GET /patients`: adapt
- `apps/web/src/pages/BookingPage.tsx` -- becomes find or register, then book
- `apps/web/src/api/client.ts` -- `ApiError` must also carry the duplicate matches
- `apps/web/e2e/appointments.ts` -- `book` picks from the drop-down: change it to search

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/` -- fourth revision: `intakes` (one per patient) and optional `patients.email`
- [x] `apps/api/src/clinicflow_api/patients/` -- `POST /patients/search`, `POST /patients`
- [x] `apps/api/src/clinicflow_api/seed.py` -- fictional intake for the seeded patients
- [x] `apps/api/tests/` -- every matrix row; the same-moment case on real connections
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- find, register, duplicate warning, then book
- [x] `apps/web/e2e/` -- find by phone and book; register; duplicate warning and register anyway
- [x] `docs/` -- architecture, activity, metrics; mark CLIN-5 done

**Acceptance Criteria:**
- E02-REQ-06: WHEN a duplicate warning is shown, the web app shall offer booking the existing patient or registering anyway.
- E02-REQ-09, E02-REQ-10: The product owner times these at release (hitl). This build only makes them possible; it records no result.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- Search, registration and booking are three steps of the "Book appointment" page, so the menu does not change.
- "Register a new patient" appears only after a search (D-10), and takes over what was searched for.
- Editing the form withdraws a duplicate warning, because the warning was about the earlier answers.
- The race test fails when the registration lock is removed.

## Plan Change Log

- 2026-12-30, owner, at the approval before the PR: a birth date before 1900-01-01 is refused. The INV-8 matrix row now says so.

## Review Triage Log

Pass 1 (quick): 0 high, 2 medium, 5 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | A name of control characters is stored blank | medium | patch | Names are respelled before the checks; test added |
| 2 | A name that grows when normalised gives a 500 | medium | patch | Same fix; test added |
| 3 | After a lost answer, the advice costs the typed form | low | patch | The message now says to press Register again, which is safe; browser test added |
| 4 | A mistyped birth year such as 0085 is accepted | low | patch | The owner chose 1900 as the earliest year; tests added |
| 5 | The log check misses phone numbers as people type them | low | patch | It now matches the usual notations |
| 6 | `+44 (0)20 …` is stored with the extra 0 | low | patch | Refused with 422; test added |
| 7 | Placeholders left in the docs | low | patch | Filled in |

## Design Notes

- **Phone:** US numbers are accepted in any usual notation and stored as `+1` and ten digits, like the seeded ones, so that search finds them; other countries need a leading `+`.
- **Email on `patients`:** it is contact data beside the phone, and E06 reads it there. The other D-11 answers go in `intakes`.
- **Same moment:** a short transaction lock makes registrations take turns. A unique constraint cannot be used, because confirmed duplicates are allowed.
- **After registering:** booking opens with 30 minutes chosen (UJ-2); staff can change it.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `alembic check` -- expected: no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
