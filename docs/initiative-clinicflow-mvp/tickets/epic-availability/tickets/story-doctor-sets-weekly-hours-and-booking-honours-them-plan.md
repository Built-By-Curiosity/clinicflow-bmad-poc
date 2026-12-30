---
title: "CLIN-7: Doctor sets weekly hours and booking honours them"
type: feature
ticket: '1'
created: '2026-12-30'
status: built
baseline_revision: '9079f63ce375ad62435e2cbece4e3aed00c68e74'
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

**Traces:** E03-REQ-01, E03-REQ-02, E03-REQ-03, E03-REQ-04, E03-REQ-05, E03-REQ-06, E03-REQ-07, INV-3, INV-5, INV-8, INV-10, OKR-1

**Problem:** Every doctor can be booked during the clinic's opening hours, whether or not they work then.

**Approach:** Store weekly hours per doctor, let doctors set their own and an ADMIN set anyone's, and make the booking check read them.

## Boundaries & Constraints

**Always:**
- INV-3 (inside availability), INV-5 (role scope), INV-8 (invalid request → no data change), INV-10 (synthetic data).
- A doctor sees and changes only their own hours; an ADMIN those of every active doctor; a RECEPTIONIST none (D-3, D-4).
- A doctor without weekly hours cannot be booked (owner, 2026-12-30).
- Hours are clinic wall-clock times per weekday, several ranges per day allowed (AD-3, AD-5). Saving replaces the doctor's whole week.
- A visit must fit inside one range.
- The `is_bookable()` signature, the refusal "outside hours" and the clash rules do not change.
- Changing hours changes no existing appointment (AD-4).

**Never:** time off and the list of affected appointments (CLIN-8, ref 4.2); showing free slots (E05); generated slot rows (AD-3); holidays.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E03-REQ-01 | Own hours | Mon 08:00–12:00 and 13:00–17:00 | 200; two Monday rows; reading returns them in order | — |
| E03-REQ-01 | Save again | A different week; an empty week | The old week is gone | — |
| E03-REQ-02 | Another doctor's | A doctor reads or saves a colleague's hours | Unchanged | 403 |
| E03-REQ-03 | Admin cover | ADMIN saves a doctor's hours | 200 | — |
| INV-8 | Not a doctor | ADMIN names a receptionist, an unknown id or a disabled doctor | Nothing stored | 404 |
| E03-REQ-04, INV-8 | Bad range | End before or equal to start; weekday 7; seconds; a time with an offset | Old week kept | 422 |
| E03-REQ-04, INV-8 | Colliding ranges | Two ranges of one day overlap or touch | Old week kept | 422 |
| E03-REQ-05, E03-REQ-06, INV-3 | Gap | Hours as in row 1; book Mon 12:15, 11:45 for 30 min, 10:00 | Refused; refused; booked | 409 "outside hours" |
| E03-REQ-05 | Per doctor | One doctor off on Monday, the other working | Only the working one can be booked, also by reschedule | 409 "outside hours" |
| E03-REQ-06 | No hours yet | A doctor without weekly hours | Not bookable | 409 "outside hours" |
| E03-REQ-05 | Clock change | 08:00 on the Mondays after both changes | Booked; the stored instant is 08:00 clinic time | — |
| E03-REQ-01 | Same moment | Two saves for one doctor at once | One of the two weeks, never a mix | — |
| INV-5 | Wrong role | RECEPTIONIST reads or saves hours | Refused | 403 |
| E03-REQ-07, INV-10 | Seed | Run twice; run after a doctor changed their hours | Opening hours once each; changed hours kept | — |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/availability/service.py` -- `is_bookable` holds the opening hours: new body; the constants move to the seed
- `apps/api/src/clinicflow_api/appointments/service.py` -- `_lock_and_check_slot` locks the doctor before it checks hours: no change
- `apps/api/src/clinicflow_api/auth/service.py` -- `lock_doctors`: reuse for saving hours; `CurrentStaff.id` for "own"
- `apps/api/src/clinicflow_api/seed.py` -- add hours for the 3 doctors when it creates them
- `apps/api/migrations/env.py` -- import the new models
- `apps/api/tests/conftest.py` -- `desk` and `committed_desk` doctors need opening hours, or every booking test fails
- `apps/web/src/pages/index.tsx` -- the menu; `login.spec.ts` lists it per role
- `apps/web/e2e/staff-accounts.spec.ts` -- how a run creates and disables its own account

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/` -- fifth revision: `weekly_hours`, with a CHECK for weekday and range
- [x] `apps/api/src/clinicflow_api/availability/` -- `GET` and `PUT /doctors/{id}/weekly-hours`; `is_bookable` reads the table
- [x] `apps/api/src/clinicflow_api/seed.py` -- opening hours for the seeded doctors
- [x] `apps/api/tests/` -- every matrix row; the same-moment case on real connections
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- "Weekly hours" page: a doctor sees their own week, an ADMIN picks a doctor
- [x] `apps/web/e2e/` -- a doctor sets hours, then a receptionist is refused outside them and books inside them
- [x] `docs/` -- architecture, activity, metrics; mark CLIN-6 done

**Acceptance Criteria:**
- E03-REQ-04: IF the API refuses a week, THEN the web app shall show why and keep what was typed.
- E03-REQ-01: WHEN hours are saved, the web app shall confirm it and show the stored week.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- The booking tests from CLIN-4 and CLIN-5 pass unchanged; only their doctors now get the opening hours as weekly hours.
- The seed gives hours only to doctors it creates, so removed hours stay removed. The migration gives the opening hours once to the seeded doctors who already exist.
- The same-moment test fails when the doctor's row is not locked.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 0 high, 1 medium, 4 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | Seeding again refills a week that was emptied on purpose | medium | patch | Hours come only with a new account; the migration covers existing seeded doctors; test added |
| 2 | On the night the clocks go back, a visit after hours can pass | low | patch | The start is now compared with the end of the range too; test added |
| 3 | A refusal stays on screen after the times are corrected | low | patch | Any edit clears it; browser test added |
| 4 | Switching doctor drops unsaved edits without a warning | low | defer | No requirement asks for a warning; in deferred-work.md |
| 5 | README does not mention hours in the seed | low | patch | Added |

Also changed: row labels such as "Day, row 2", because "Day 2" could be read as a weekday.

## Design Notes

- **Whole week at once:** one `PUT` with every range avoids separate add, change and delete routes, and a half-saved week.
- **Touching ranges are refused:** 08:00–12:00 plus 12:00–17:00 would refuse a visit across noon; one range says the same without that trap.
- **Lock:** saving locks the doctor's row, as booking does, so a save and a booking take turns.
- **Browser test:** it creates its own doctor and disables them at the end, because the seeded doctors are shared by tests that run at the same time.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `alembic check` -- expected: no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
