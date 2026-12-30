---
title: "CLIN-8: Time off is blocked and affected appointments listed"
type: feature
ticket: '2'
created: '2026-12-30'
status: built
baseline_revision: 'fb3f5d2fc3d69a22289f25adfdda890debfdcb13'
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

**Traces:** E03-REQ-08, E03-REQ-09, E03-REQ-10, E03-REQ-11, INV-3, INV-5, INV-8

**Problem:** A doctor who is away can still be booked, and nobody sees which existing appointments no longer fit after a change of hours.

**Approach:** Add time-off blocks that the booking check respects, and one live list of booked appointments outside their doctor's availability.

## Boundaries & Constraints

**Always:**
- INV-3 (inside availability), INV-5 (role scope), INV-8 (invalid request → no data change).
- A doctor manages only their own time off; an ADMIN that of any active doctor; a RECEPTIONIST none (D-3, D-4).
- A time-off block can be removed, which makes the time bookable again; it cannot be edited (owner, 2026-12-30).
- The list appears in two places (owner, 2026-12-30): beside the doctor's hours and time off, for whoever changes them; and on the Appointments page, for all doctors, until each appointment is moved or cancelled.
- A doctor sees only their own affected appointments.
- Only booked appointments that have not started are listed, because no other can be changed.
- Hours and time-off changes never change an appointment (AD-4).
- Weekly-hours behaviour, the "outside hours" refusal, the `is_bookable()` signature and the clash rules do not change.

**Never:** moving or cancelling affected appointments automatically; a reason for time off, which may be health data; repeating time off or holidays; free slots and day views (E05).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E03-REQ-08 | Add | ADMIN blocks a doctor's Tue 08:00–17:00; a doctor blocks their own time | Stored and listed in time order | — |
| E03-REQ-08 | Remove | A block of that doctor | Gone; the time can be booked again | 404 for an unknown block or another doctor's |
| E03-REQ-08, INV-5 | Not allowed | A doctor on a colleague's time off; a RECEPTIONIST | Nothing stored or removed | 403 |
| INV-8 | Bad block | End before or equal to start; no offset; seconds; not a doctor or disabled | Nothing stored | 422; 404 |
| INV-8 | Already over | A block that ends now or earlier | Nothing stored | 409 "in the past" |
| E03-REQ-09, INV-3 | Overlap | Book or move to a time that touches, partly overlaps or lies inside the block | Only the touching one succeeds | 409 "outside availability" |
| E03-REQ-10 | Existing | Tue 09:00 booked before the block | Still booked, no audit entry | — |
| E03-REQ-11 | Affected by time off | Same block | Tue 09:00 listed with patient, doctor and time | — |
| E03-REQ-11 | Affected by hours | Week shortened so that an appointment falls outside | Listed | — |
| E03-REQ-11 | Not affected | Cancelled; already started; inside hours; moved back inside | Not listed | — |
| E03-REQ-11 | Clock change | Hours 08:00–17:00, 08:00 on the Mondays after both changes | Not listed | — |
| E03-REQ-11, INV-5 | Who may read | DOCTOR for a colleague or for everyone; RECEPTIONIST and ADMIN for everyone | Refused; allowed | 403 |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/availability/{routes,service}.py` -- `_doctor_in_reach` and `lock_doctors`: reuse for time off; `is_bookable` also checks the blocks
- `apps/api/src/clinicflow_api/appointments/service.py` -- `_lock_and_check_slot` picks the refusal; `list_day` shows how names are added
- `apps/api/src/clinicflow_api/appointments/routes.py` -- the router allows no DOCTOR, so the list needs its own role check
- `apps/web/src/pages/WeeklyHoursPage.tsx` -- add time off and the list; its menu item becomes "Availability"
- `apps/web/src/pages/AppointmentsPage.tsx` -- add the list; picking an entry opens that day
- `apps/web/src/clinicTime.ts` -- `fromClinicTime` for the block's start and end
- `apps/web/e2e/weekly-hours.spec.ts` -- creates its own doctor: share that

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/` -- sixth revision: `time_off`, with a CHECK that the end is after the start
- [x] `apps/api/src/clinicflow_api/availability/` -- list, add and remove time off; the booking check reads it
- [x] `apps/api/src/clinicflow_api/appointments/` -- `GET /appointments/outside-availability`
- [x] `apps/api/tests/` -- every matrix row; a block and a booking at the same moment on real connections
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- time off on the "Availability" page; the list in both places
- [x] `apps/web/e2e/` -- the ADMIN blocks a day, sees the affected appointment, a new booking is refused, the receptionist moves the affected one
- [x] `docs/` -- architecture, activity, metrics; mark CLIN-7 done

**Acceptance Criteria:**
- E03-REQ-11: WHEN hours are saved or time off is added or removed, the web app shall refresh the list without a reload.
- E03-REQ-11: WHEN an affected appointment is moved or cancelled, the web app shall take it off the list.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- `is_bookable()` and the list share one rule, `Availability.allows()`. The list loads all hours and time off at once instead of asking per appointment.
- The same-moment test shows that a booking is always either refused or listed. It does not prove the lock itself, because the live list would show such a booking anyway.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 0 high, 1 medium, 2 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | Doctors are told to move appointments on a page they cannot open | medium | patch | The text now says that the front desk can do it |
| 2 | Removing a block clears what was typed for a new one | low | patch | Only adding clears the fields; browser test added |
| 3 | On the night the clocks go back, a visit starting exactly when hours end passes | low | patch | The CLIN-7 conditions are restored; test added |

## Design Notes

- **Live list, nothing stored:** it is worked out from appointments, hours and time off on each request, so it cannot go stale.
- **One rule:** the list uses `is_bookable()`, so booking and the list cannot disagree.
- **Where the route lives:** in `appointments`, because `availability` must not depend on it (architecture, dependency direction).
- **Refusal:** "outside availability" for time off, as the story says; "outside hours" stays for weekly hours.
- **Lock:** adding time off locks the doctor's row, as booking does, so no booking can slip in at the same moment without being listed.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `alembic check` -- expected: no pending model changes
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
