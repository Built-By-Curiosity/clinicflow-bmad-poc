---
type: epic
title: "Daily views"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-5]
okrs: []
invariants: [INV-5, INV-7]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: [epic-staff-access, epic-booking, epic-patients-intake, epic-availability]
refined: true
risk: low
---

# Daily views

## Description

Each role opens on its own day: the front desk sees all doctors with free slots and quick actions,
a doctor sees their own list, and the manager sees everything plus daily counts (PRD Epic map, E05;
D-12; UJ-5).

## Outcome

Each of the three roles sees the view described in D-12 for the clinic's current day.

## OKRs

Moves no OKR directly (PRD Capabilities Matrix, CAP-5).

## Invariants

- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email and date of birth out of every application log.

## Requirements

- **E05-REQ-01 — Front desk day:** WHEN a receptionist logs in, the web app shall open on today's appointments for all doctors. (D-12)
- **E05-REQ-02 — Free slots:** The front-desk view shall show each doctor's free 15-minute starts for the day. (D-12, AD-5)
- **E05-REQ-03 — Quick actions:** The front-desk view shall offer book, reschedule and cancel for the shown day. (D-12)
- **E05-REQ-04 — Doctor day:** WHEN a doctor logs in, the web app shall open on that doctor's own appointments for today, with visit type and reason. (D-12)
- **E05-REQ-05 — Own day only:** IF a doctor requests another doctor's day, THEN the ClinicFlow API shall reject the request with HTTP 403.
- **E05-REQ-06 — Manager day:** WHEN an ADMIN logs in, the web app shall open on today's appointments for all doctors. (D-12)
- **E05-REQ-07 — Daily counts:** The manager view shall show today's counts of appointments, cancellations, late cancellations and reminders queued. (D-12)
- **E05-REQ-08 — Clinic-local today:** The daily views shall take "today" as the clinic-local date. (AD-5)

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-9) | Each role opens on its own day | E05-REQ-01..08 | INV-5, INV-7 | — |

## Done when

- Logging in as each of the three roles opens that role's D-12 view for the clinic-local day.
- A doctor is refused another doctor's day (INV-5).
- The manager's counts match the day's appointments, cancellations and late cancellations in the database.

## Boundaries

- Non-goal: reports, exports or charts; the PRD asks only for the current day.
- Touch point: reminders-queued count — read through the reminders service; owner: epic-reminders.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E05: Daily views)
- brief — docs/brief.md, D-12
- architecture — docs/architecture.md, AD-5, AD-8

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic; query shape chosen in the build plan.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: until epic-reminders lands, the reminders-queued count reads 0 through a reminders-service function (same pattern as AD-10). See the initiative Notes.
