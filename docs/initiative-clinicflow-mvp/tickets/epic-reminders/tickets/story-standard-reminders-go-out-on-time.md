---
id: 1
jira: CLIN-10
type: story
title: "Standard reminders go out on time"
parent: epic-reminders
covers: [E06-REQ-01, E06-REQ-02, E06-REQ-03, E06-REQ-04, E06-REQ-05]
okrs: [OKR-3]
invariants: [INV-7]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: ["2.1", "3.1"]
refined: true
hitl: false
risk: medium
---

# CLIN-10: Standard reminders go out on time

## Description

A booking made a day or more ahead gets an email and an SMS reminder 24 h before, sent by the
background job through the mock sender and recorded. This proves the reminder mechanism (OKR-3
Passable) before the edge cases in story 2.

## Requirements

- **E06-REQ-01 — Standard reminder:** WHEN an appointment is booked 24 h or more ahead, the reminders service shall queue email and SMS reminders due 24 h before.
- **E06-REQ-02 — Send when due:** WHEN a queued reminder falls due, the scheduler shall send it through the mock sender.
- **E06-REQ-03 — Record the send:** WHEN the mock sender accepts a reminder, the scheduler shall mark it sent with the sent time.
- **E06-REQ-04 (OKR-3) — On time:** The scheduler shall mark each reminder sent no earlier than its due time and no later than 60 s after it.
- **E06-REQ-05 — Sender log without patient fields:** The mock sender shall record each message's appointment id, channel and send time, without patient fields.

## Invariants & Boundaries

- Binding invariants: `INV-7` (no patient fields in logs)
- Must not change: the `plan_for_appointment()` / `cancel_for_appointment()` calls epic-booking makes; booking results.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E06-REQ-01 | Clock Mon 09:00; book Thu 10:00 | 2 queued rows (email, SMS), due Wed 10:00 | API test (injected clock) |
| E06-REQ-01 DST | Book across a daylight-saving change | Due = start minus exactly 24 h elapsed | API test |
| E06-REQ-02/03 | Clock moved to Wed 10:00:00 | Both rows sent; mock sender holds 2 messages | API test |
| E06-REQ-04 | Clock at Wed 09:59:59 | Nothing sent yet | API test |
| E06-REQ-04 | Clock at Wed 10:00:30 | Sent time between 10:00:00 and 10:01:00 | API test |
| E06-REQ-05 / INV-7 | Inspect mock sender log and captured logs | Appointment id, channel, time only; no patient fields | API test |

Verify: with the test clock, book an appointment 3 days ahead, move the clock to 24 h before its start, and see two sends (email and SMS) recorded within 60 s.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-reminders/epic-reminders.md, section Requirements
- architecture — docs/architecture.md, AD-5 (elapsed 24 h), AD-10 (outbox + scheduler, injectable clock)
- brief — docs/brief.md, D-1, D-14

## Notes

- Note: the patients seeded by epic-booking have no email (the optional email field comes with epic-patients-intake); this story's tests use patients with both email and phone.
- Decision: 2026-12-30 — The basic rules of E06-REQ-08, E06-REQ-09 and E06-REQ-10 are built in CLIN-10 (owner), so that no wrong reminder goes out before CLIN-11.
