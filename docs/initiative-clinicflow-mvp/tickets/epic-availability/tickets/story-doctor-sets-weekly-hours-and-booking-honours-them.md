---
id: 1
jira: CLIN-7
type: story
title: "Doctor sets weekly hours and booking honours them"
parent: epic-availability
covers: [E03-REQ-01, E03-REQ-02, E03-REQ-03, E03-REQ-04, E03-REQ-05, E03-REQ-06, E03-REQ-07]
okrs: [OKR-1]
invariants: [INV-3, INV-5, INV-8, INV-10]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: ["1.1", "2.1"]
refined: true
hitl: false
risk: medium
---

# CLIN-7: Doctor sets weekly hours and booking honours them

## Description

Each doctor owns their weekly hours, the ADMIN can cover for any doctor, and booking now checks the
doctor's real hours instead of the clinic opening hours (D-3, D-4, AD-4 build order).

## Requirements

- **E03-REQ-01 — Own hours:** WHEN a doctor saves weekly hours of weekday, start and end, the ClinicFlow API shall store them for that doctor.
- **E03-REQ-02 — Not another doctor's:** IF a doctor edits another doctor's availability, THEN the ClinicFlow API shall reject the request with HTTP 403.
- **E03-REQ-03 — Admin cover:** WHEN an ADMIN saves availability for any doctor, the ClinicFlow API shall store it.
- **E03-REQ-04 — Valid range:** IF an end time is not after its start time, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-05 (OKR-1) — Booking reads hours:** WHEN a booking or reschedule is checked, the availability service shall use that doctor's weekly hours for the clinic-local date.
- **E03-REQ-06 — Outside hours refused:** IF a booking or reschedule falls outside the doctor's weekly hours, THEN the ClinicFlow API shall reject the request.
- **E03-REQ-07 — Seed hours:** The seed script shall give the 3 doctors weekly hours equal to the clinic opening hours.

## Invariants & Boundaries

- Binding invariants: `INV-3` (inside availability), `INV-5` (role scope), `INV-8` (server validation), `INV-10` (synthetic data)
- Must not change: the `availability.is_bookable()` signature used by epic-booking; clash rules.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E03-REQ-01 | Dr. Moreno saves Mon 08:00–12:00 and Mon 13:00–17:00 | Stored as two rows for Monday | API test |
| E03-REQ-02 | Dr. Moreno edits Dr. Becker's hours | 403 | API test |
| E03-REQ-03 | ADMIN edits Dr. Becker's hours | 200 | API test |
| E03-REQ-04 / INV-8 | Start 12:00, end 08:00 | 422; nothing stored | API test |
| E03-REQ-05/06 | Book Dr. Moreno Mon 12:15 (gap); Mon 10:00 | Gap refused; 10:00 booked | API test |
| E03-REQ-05 DST | Hours Mon 08:00–17:00; book 08:00 on the Monday after a daylight-saving change | Booked; stored instant = 08:00 clinic time | API test |
| INV-5 | RECEPTIONIST edits hours | 403 | API test |
| E03-REQ-07 | Run seed twice | Each doctor has the opening hours once | API test |
| E2E | Doctor sets hours in the browser, receptionist books outside them | Refusal reason shown | Playwright |

Verify: Dr. Moreno sets Monday 08:00–12:00 in the browser; a receptionist's Monday 13:00 booking with her is refused and a 10:00 booking succeeds.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-availability/epic-availability.md, section Requirements
- architecture — docs/architecture.md, AD-3 (weekly hours + time off), AD-4 (is_bookable), AD-5 (time), AD-12 (seed)
- brief — docs/brief.md, D-3, D-4

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens.
