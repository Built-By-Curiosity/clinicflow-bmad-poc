---
id: 2
jira: CLIN-5
type: story
title: "Receptionist reschedules or cancels"
parent: epic-booking
covers: [E04-REQ-08, E04-REQ-09, E04-REQ-10, E04-REQ-14, E04-REQ-15, E04-REQ-16, E04-REQ-17, E04-REQ-18, E04-REQ-19, E04-REQ-20]
okrs: [OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-5, INV-6, INV-8]
context: [docs/architecture.md, docs/prd.md]
after: [1]
refined: true
hitl: false
risk: high
---

# CLIN-5: Receptionist reschedules or cancels

## Description

A receptionist moves an appointment under the same clash rules, or cancels it with a reason, and
every change is audited (UJ-3). A cancelled slot is free to book again.

## Requirements

- **E04-REQ-14 — Reschedule:** WHEN a receptionist reschedules an appointment, the ClinicFlow API shall move it after the same clash and availability checks.
- **E04-REQ-15 — Own slot ignored:** WHEN the clash check runs for a reschedule, the ClinicFlow API shall ignore the appointment's own current slot.
- **E04-REQ-16 — Cancel needs reason:** IF a cancellation has no reason, THEN the ClinicFlow API shall reject it.
- **E04-REQ-17 — Cancel:** WHEN a receptionist cancels an appointment with a reason, the ClinicFlow API shall set its status to cancelled.
- **E04-REQ-18 — Late cancellation:** WHEN a cancellation happens less than 24 h before the start, the ClinicFlow API shall flag the cancellation late.
- **E04-REQ-19 — Reschedule never late:** The ClinicFlow API shall never flag a reschedule late.
- **E04-REQ-08 — Audit entry:** WHEN an appointment is rescheduled or cancelled, the appointments service shall write one audit entry in the same transaction.
- **E04-REQ-09 (OKR-3) — Plan reminders:** WHEN an appointment is rescheduled, the appointments service shall call the reminder planning function.
- **E04-REQ-10 (OKR-3) — Cancel reminders:** WHEN an appointment is cancelled, the appointments service shall call the reminder cancelling function.
- **E04-REQ-20 — Change screens:** WHEN a receptionist reschedules or cancels in the web app, the web app shall show the result or its refusal reason.

## Invariants & Boundaries

- Binding invariants: `INV-1` (no doctor clash), `INV-2` (no patient clash), `INV-3` (inside availability), `INV-5` (role scope), `INV-6` (audit trail), `INV-8` (server validation)
- Must not change: booking behaviour from story 1.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E04-REQ-14/15 | 30-min appointment 09:00 moved to 09:15 (overlaps its own old slot) | 200; new start 09:15 | API test |
| E04-REQ-14 | Move into another patient's slot of the same doctor | 409 "doctor busy"; original unchanged | API test |
| E04-REQ-14 | Move to Sunday | Refused "outside hours"; original unchanged | API test |
| E04-REQ-16 | Cancel with empty reason | 422; still booked | API test |
| E04-REQ-17 | Cancel with reason; then book the same slot again | Status cancelled; new booking 201 | API test |
| E04-REQ-18 | Cancel 23 h 59 min before start; another 24 h 1 min before | First late = true; second late = false | API test (injected clock) |
| E04-REQ-19 | Reschedule 1 h before start | No late flag | API test |
| E04-REQ-08 / INV-6 | One reschedule, one cancel | 1 audit row each, with the changed field names | API test |
| E04-REQ-09/10 | Reschedule; cancel | Planning function called on reschedule; cancelling function on cancel | API test (spy) |
| E04-REQ-20 | Reschedule and cancel in the browser | Result shown; clash shows its reason | Playwright |

Verify: in the browser, move an appointment 15 minutes later into its own partly overlapping slot and see it succeed; cancel another 3 h before its start without a reason (refused), then with a reason (flagged late).

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-booking/epic-booking.md, section Requirements
- architecture — docs/architecture.md, AD-2, AD-8, AD-10, AD-13
- prd — docs/prd.md, section Deferred decisions and risks (OQ-5)

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens.
- High risk check: reschedule two appointments into each other's slot at the same moment; neither ends in a clash.
