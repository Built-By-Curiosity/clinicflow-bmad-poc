---
id: 2
jira: CLIN-8
type: story
title: "Time off is blocked and affected appointments listed"
parent: epic-availability
covers: [E03-REQ-08, E03-REQ-09, E03-REQ-10, E03-REQ-11]
okrs: []
invariants: [INV-3, INV-5, INV-8]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: [1]
refined: true
hitl: false
risk: medium
---

# CLIN-8: Time off is blocked and affected appointments listed

## Description

When Dr. Moreno is off sick, the practice manager blocks her day; nothing new can be booked in it,
and the appointments already in it are listed so the front desk can move them (UJ-4).

## Requirements

- **E03-REQ-08 — Time off:** WHEN a doctor for themselves or an ADMIN for any doctor adds a time-off block, the ClinicFlow API shall store it.
- **E03-REQ-09 — Time off refused:** IF a booking or reschedule overlaps a time-off block of the doctor, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-10 — Existing appointments kept:** WHEN hours or time off change, the ClinicFlow API shall keep existing appointments booked.
- **E03-REQ-11 — Affected appointments listed:** WHEN hours or time off change, the web app shall list the booked appointments now outside the doctor's availability.

## Invariants & Boundaries

- Binding invariants: `INV-3` (inside availability), `INV-5` (role scope), `INV-8` (server validation)
- Must not change: weekly-hours behaviour from story 1.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E03-REQ-08 | ADMIN blocks Dr. Moreno Tue 08:00–17:00 | Stored | API test |
| E03-REQ-08 / INV-5 | Dr. Becker blocks Dr. Moreno's time | 403 | API test |
| INV-8 | Block with end before start | 422; nothing stored | API test |
| E03-REQ-09 | Book Dr. Moreno Tue 10:00 | Refused "outside availability" | API test |
| E03-REQ-10 | Dr. Moreno had Tue 09:00 booked before the block | Still booked | API test |
| E03-REQ-11 | Same block | Tue 09:00 appointment listed as affected | API test + Playwright |
| E03-REQ-11 hours | Weekly hours shortened so an existing appointment falls outside | That appointment listed | API test |

Verify: the ADMIN blocks Dr. Moreno's Tuesday in the browser; her existing Tuesday appointment is listed and a new Tuesday booking is refused.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-availability/epic-availability.md, section Requirements
- architecture — docs/architecture.md, AD-3, AD-4
- prd — docs/prd.md, section Journeys (UJ-4)

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens.
