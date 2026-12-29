---
type: epic
title: "Reminders"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-6]
okrs: [OKR-3]
invariants: [INV-7]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: [epic-booking, epic-patients-intake]
refined: true
risk: high
---

# Reminders

## Description

Reminders are planned, replaced and skipped by rule when appointments change, and a background job
sends them through the mock sender and records each send. It fills in the reminder calls Booking
(E04) already makes (PRD Epic map, E06; AD-10).

## Outcome

Every appointment in the scripted scenario of 30 appointments gets a correctly timed reminder or is
correctly skipped, with no ghost reminders (OKR-3).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-3 | Share of scenario appointments whose reminder is correctly timed or correctly skipped, per the mock sender's log | No reminders | 100% of standard bookings | 100% incl. short-notice, reschedule, cancel | Good, and no duplicate reminder after an API restart | One scripted scenario of about 30 appointments; read at release | 1 (Passable), 2 (Good, Excellent) |

Counter-metric owned here: reminders recorded for cancelled appointments = 0.

## Invariants

- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email and date of birth out of every application log.

## Requirements

- **E06-REQ-01 — Standard reminder:** WHEN an appointment is booked 24 h or more ahead, the reminders service shall queue email and SMS reminders due 24 h before. (D-1)
- **E06-REQ-02 — Send when due:** WHEN a queued reminder falls due, the scheduler shall send it through the mock sender. (AD-10)
- **E06-REQ-03 — Record the send:** WHEN the mock sender accepts a reminder, the scheduler shall mark it sent with the sent time. (AD-10)
- **E06-REQ-04 (OKR-3) — On time:** The scheduler shall mark each reminder sent no earlier than its due time and no later than 60 s after it. (AD-10)
- **E06-REQ-05 — Sender log without patient fields:** The mock sender shall record each message's appointment id, channel and send time, without patient fields. (INV-7)
- **E06-REQ-06 — Short notice:** WHEN an appointment is booked 2 to 24 h ahead, the reminders service shall queue its reminders due 2 h before. (D-2, OQ-2)
- **E06-REQ-07 — Under 2 hours:** WHEN an appointment is booked less than 2 h ahead, the reminders service shall queue no reminder. (OQ-2)
- **E06-REQ-08 — No email:** IF the patient has no email, THEN the reminders service shall queue the SMS reminder only. (OQ-4)
- **E06-REQ-09 — Reschedule replaces:** WHEN an appointment is rescheduled, the reminders service shall cancel its queued reminders and queue new ones for the new start. (OQ-5)
- **E06-REQ-10 — Cancel stops reminders:** WHEN an appointment is cancelled, the reminders service shall mark its queued reminders cancelled.
- **E06-REQ-11 — At most once:** IF the API restarts or two schedulers run, THEN the scheduler shall send each reminder at most once. (AD-10)
- **E06-REQ-12 (OKR-3) — Scenario score:** WHEN the scripted scenario of 30 appointments runs, the scenario test shall report the share correctly timed or correctly skipped.
- **E06-REQ-13 — Ghost count:** WHEN the scripted scenario runs, the scenario test shall report the count of reminders recorded for cancelled appointments.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-10) | Standard reminders go out on time | E06-REQ-01..05 | INV-7 | OKR-3 (Passable) |
| **2** (CLIN-11) | Reminder edge cases and the full scenario | E06-REQ-06..13 | INV-7 | OKR-3 (Good, Excellent) |

## Done when

- The scripted scenario of 30 appointments reads 100% correctly timed or correctly skipped, including short-notice, reschedule and cancel cases (OKR-3 Good).
- The scenario records 0 reminders for cancelled appointments.
- Restarting the API mid-scenario sends no reminder twice (OKR-3 Excellent).
- The mock sender log and application logs hold no patient name, phone, email or date of birth (INV-7).

## Boundaries

- Non-goal: a real email or SMS provider; reminder consent or opt-out (OQ-3 gate); no-show measurement.
- Touch point: `reminders.plan_for_appointment()` / `reminders.cancel_for_appointment()` — called by epic-booking; bodies filled here; owner: epic-reminders.
- Touch point: reminders-queued count — read by epic-daily-views; owner: epic-reminders.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E06: Reminders); section Deferred decisions and risks (OQ-2, OQ-4, OQ-5)
- brief — docs/brief.md, D-1, D-2, D-14
- architecture — docs/architecture.md, AD-5, AD-10, AD-13

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic.
