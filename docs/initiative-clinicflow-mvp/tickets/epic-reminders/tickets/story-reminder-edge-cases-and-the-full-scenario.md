---
id: 2
jira: CLIN-11
type: story
title: "Reminder edge cases and the full scenario"
parent: epic-reminders
covers: [E06-REQ-06, E06-REQ-07, E06-REQ-08, E06-REQ-09, E06-REQ-10, E06-REQ-11, E06-REQ-12, E06-REQ-13]
okrs: [OKR-3]
invariants: [INV-7]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: [1, "2.2"]
refined: true
hitl: false
risk: high
---

# CLIN-11: Reminder edge cases and the full scenario

## Description

Short-notice, same-day, no-email, reschedule, cancel and restart cases follow the PRD rules, and a
scripted scenario of 30 appointments proves it with a score (OKR-3 Good and Excellent).

## Requirements

- **E06-REQ-06 — Short notice:** WHEN an appointment is booked 2 to 24 h ahead, the reminders service shall queue its reminders due 2 h before.
- **E06-REQ-07 — Under 2 hours:** WHEN an appointment is booked less than 2 h ahead, the reminders service shall queue no reminder.
- **E06-REQ-08 — No email:** IF the patient has no email, THEN the reminders service shall queue the SMS reminder only.
- **E06-REQ-09 — Reschedule replaces:** WHEN an appointment is rescheduled, the reminders service shall cancel its queued reminders and queue new ones for the new start.
- **E06-REQ-10 — Cancel stops reminders:** WHEN an appointment is cancelled, the reminders service shall mark its queued reminders cancelled.
- **E06-REQ-11 — At most once:** IF the API restarts or two schedulers run, THEN the scheduler shall send each reminder at most once.
- **E06-REQ-12 (OKR-3) — Scenario score:** WHEN the scripted scenario of 30 appointments runs, the scenario test shall report the share correctly timed or correctly skipped.
- **E06-REQ-13 — Ghost count:** WHEN the scripted scenario runs, the scenario test shall report the count of reminders recorded for cancelled appointments.

## Invariants & Boundaries

- Binding invariants: `INV-7` (no patient fields in logs)
- Must not change: standard 24 h behaviour from story 1.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E06-REQ-06 | Book 10 h ahead | Reminders due 2 h before start | API test (injected clock) |
| E06-REQ-06 edge | Book exactly 24 h ahead; exactly 2 h ahead | 24 h rule; 2 h rule | API test |
| E06-REQ-07 | Book 90 min ahead | No reminder rows | API test |
| E06-REQ-08 | Patient without email | SMS row only; no error | API test |
| E06-REQ-09 | Book 3 days ahead, then reschedule to 5 h ahead | Old rows cancelled; new rows due 2 h before the new start | API test |
| E06-REQ-10 | Cancel before the due time | Rows cancelled; nothing sent | API test |
| E06-REQ-11 | Two scheduler runs claim the same due rows at once; restart mid-run | Each reminder sent once | API test, real Postgres |
| E06-REQ-12/13 | Scenario: 30 appointments mixing every case above | Prints 30/30 correct, 0 ghost reminders | Scenario test in CI |
| INV-7 | Captured logs over the scenario | No patient fields | API test |

Verify: run the scenario test; it reports 30 of 30 correct, 0 ghost reminders, and 0 duplicate sends after a restart.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-reminders/epic-reminders.md, section Requirements
- prd — docs/prd.md, section Deferred decisions and risks (OQ-2, OQ-4, OQ-5); section OKRs (OKR-3)
- architecture — docs/architecture.md, AD-5, AD-10

## Notes

- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: "exactly 24 h ahead" takes the 24 h rule and "exactly 2 h ahead" takes the 2 h rule (PRD: ≥24 h → 24 h; 2–24 h → 2 h; <2 h → none).
- High risk check: run the scenario with the API restarted at a random step 10 times; the score never drops below 100%.
- Decision: 2026-12-30 — The basic rules of E06-REQ-08, E06-REQ-09 and E06-REQ-10 are built in CLIN-10 (owner), so that no wrong reminder goes out before CLIN-11. CLIN-11 still verifies them with its edge cases and the scenario.
- Note: 2026-12-30 — From the CLIN-10 review: the scheduler sends and then saves, so a crash between the two sends a reminder twice. E06-REQ-11 has to close this.
- Decision: 2026-12-30 — E06-REQ-09 applies when the start changes: a change of doctor or length alone neither replaces nor adds reminders (owner).
