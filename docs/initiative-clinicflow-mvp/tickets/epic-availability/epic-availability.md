---
type: epic
title: "Availability"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-3]
okrs: [OKR-1]
invariants: [INV-3, INV-5, INV-8, INV-10]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: [epic-staff-access, epic-booking]
refined: true
risk: medium
---

# Availability

## Description

Doctors set their own weekly hours, the practice manager can edit any doctor's hours and block time
off, and booking checks the real hours instead of the clinic opening hours (PRD Epic map, E03;
UJ-4).

## Outcome

A doctor sets their hours and a booking outside them is refused, so receptionists only see bookable
times (INV-3, OKR-1).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Time to book a known patient, search to confirmed booking | Unknown (paper) | ≤ 60 s | ≤ 45 s | ≤ 30 s | Human runs 5 timed bookings; median; read at release (timed in epic-patients-intake) | 1 |

## Invariants

- **INV-3 — Inside availability:** IF a booking or reschedule falls outside the doctor's availability, THEN the ClinicFlow API shall reject the request.
- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow API shall reject the request without a data change.
- **INV-10 — Synthetic data:** The ClinicFlow seed data shall contain only fictional people.

## Requirements

- **E03-REQ-01 — Own hours:** WHEN a doctor saves weekly hours of weekday, start and end, the ClinicFlow API shall store them for that doctor. (D-3, AD-3)
- **E03-REQ-02 — Not another doctor's:** IF a doctor edits another doctor's availability, THEN the ClinicFlow API shall reject the request with HTTP 403. (D-3)
- **E03-REQ-03 — Admin cover:** WHEN an ADMIN saves availability for any doctor, the ClinicFlow API shall store it. (D-4)
- **E03-REQ-04 — Valid range:** IF an end time is not after its start time, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-05 (OKR-1) — Booking reads hours:** WHEN a booking or reschedule is checked, the availability service shall use that doctor's weekly hours for the clinic-local date. (AD-3, AD-4)
- **E03-REQ-06 — Outside hours refused:** IF a booking or reschedule falls outside the doctor's weekly hours, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-07 — Seed hours:** The seed script shall give the 3 doctors weekly hours equal to the clinic opening hours. (AD-12)
- **E03-REQ-08 — Time off:** WHEN a doctor for themselves or an ADMIN for any doctor adds a time-off block, the ClinicFlow API shall store it. (D-3, D-4)
- **E03-REQ-09 — Time off refused:** IF a booking or reschedule overlaps a time-off block of the doctor, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-10 — Existing appointments kept:** WHEN hours or time off change, the ClinicFlow API shall keep existing appointments booked. (AD-4)
- **E03-REQ-11 — Affected appointments listed:** WHEN hours or time off change, the web app shall list the booked appointments now outside the doctor's availability. (AD-4)

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-7) | Doctor sets weekly hours and booking honours them | E03-REQ-01..07 | INV-3, INV-5, INV-8, INV-10 | OKR-1 |
| **2** (CLIN-8) | Time off is blocked and affected appointments listed | E03-REQ-08..11 | INV-3, INV-5, INV-8 | — |

## Done when

- A doctor sets their own hours and is refused on another doctor's (D-3, INV-5).
- A booking outside the doctor's hours or inside a time-off block is refused (INV-3).
- The ADMIN blocks a doctor's sick day and sees the appointments it affects (UJ-4, D-4).

## Boundaries

- Non-goal: pre-generated slot rows (AD-3); recurring exceptions or holidays calendars; automatic cancellation of affected appointments.
- Touch point: `availability.is_bookable()` — signature fixed by epic-booking; body replaced here; owner: epic-availability.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E03: Availability)
- brief — docs/brief.md, D-3, D-4
- architecture — docs/architecture.md, AD-3, AD-4, AD-5, AD-12

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic; how affected appointments are shown is chosen in the build plan (spine, Explicitly deferred decisions).
