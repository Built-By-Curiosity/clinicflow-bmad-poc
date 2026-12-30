---
title: "CLIN-11: Reminder edge cases and the full scenario"
type: feature
ticket: '2'
created: '2026-12-30'
status: built
baseline_revision: '10edfabe99400f1c50a9e693d37ed0fc42434c40'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E06-REQ-06, E06-REQ-07, E06-REQ-08, E06-REQ-09, E06-REQ-10, E06-REQ-11, E06-REQ-12, E06-REQ-13, OKR-3, INV-7

**Problem:** Appointments booked less than 24 h ahead get no reminder, a crash between sending and saving sends one twice, and nothing yet measures OKR-3.

**Approach:** Add the 2 h rule, save a claim before each send, and score a scripted scenario of 30 appointments in CI.

## Boundaries & Constraints

**Always:**
- INV-7: no patient fields in any log, checked over the whole scenario.
- The standard 24 h behaviour and the calls booking makes stay as they are.
- Exactly 24 h ahead takes the 24 h rule, exactly 2 h ahead the 2 h rule (owner, Gate 4).
- A change of doctor or length alone neither replaces nor adds reminders (owner, 2026-12-30).
- At most once beats at least once: a reminder whose send was cut off by a crash is never sent again.

**Never:** a real provider; a screen or an alert for reminders that were cut off; walk-in reminders; a change to booking results.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E06-REQ-06 | Short notice | Book 10 h ahead | Due 2 h before the start | — |
| E06-REQ-06 | Limits | Exactly 24 h; 1 s less; exactly 2 h | 24 h rule; 2 h rule; 2 h rule, due now | — |
| E06-REQ-07 | Too short | 90 min ahead; 1 s under 2 h | No rows | — |
| E06-REQ-08 | No email | Short notice, patient without email | SMS only | — |
| E06-REQ-09 | Moved closer | Booked 3 days ahead, moved to 5 h ahead | Old rows cancelled, new ones due 2 h before the new start | — |
| E06-REQ-09 | Moved too close | Moved to 1 h ahead | Old rows cancelled, no new ones | — |
| E06-REQ-09 | Same start | Doctor or length changed, before or after the 24 h reminder went out | Rows unchanged, no second reminder | — |
| E06-REQ-10 | Cancelled | Before the due time; between the claim and the send | Rows cancelled, nothing sent | — |
| E06-REQ-11 | Two schedulers | Both run over the same due rows at once | Each sent once | — |
| E06-REQ-11 | Crash after the send | Accepted, not saved, then restarted | Not sent again; the row stays `sending` | — |
| E06-REQ-11 | Crash before the send | Claimed, not sent, then restarted | Not sent: the outcome is unknown | — |
| E06-REQ-11 | Refused send | The sender raises | Back to queued and tried again | Type and place logged |
| E06-REQ-12, 13 | Scenario | 30 appointments mixing every case, by the fake clock | Reports 30/30 correct, 0 ghost, 0 duplicate reminders | The test fails below 100% |
| E06-REQ-11, 12 | Restarts | The scenario 10 times, restarted at a random step (fixed seeds) | The same score each time | — |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/reminders/service.py` -- `plan_for_appointment()`, `cancel_for_appointment()`, `send_due()`, `_send()`
- `apps/api/src/clinicflow_api/reminders/models.py` -- `ReminderStatus` and its CHECK list
- `apps/api/src/clinicflow_api/appointments/models.py` -- `AuditEntry.changed_fields` tells whether the start changed
- `apps/api/tests/conftest.py` -- `committed_desk` for tests that need two database connections
- `apps/api/tests/test_reminders.py` -- helpers; two CLIN-10 tests expect no reminder under 24 h

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/migrations/versions/0008_reminder_sending.py`, `reminders/models.py` -- the status `sending`
- [x] `apps/api/src/clinicflow_api/reminders/service.py` -- 2 h rule, same start, claim before send
- [x] `apps/api/tests/test_reminders.py` -- every matrix row but the scenario
- [x] `apps/api/tests/test_reminder_scenario.py` -- the scenario, its score, and the 10 restarts
- [x] `docs/` -- architecture, PRD (OKR-3 reading, same-start rule), activity, metrics; mark CLIN-10 done

**Acceptance Criteria:**
- E06-REQ-12: The scenario shall compare the mock sender's log with results written out by hand, not worked out by the code under test.
- E06-REQ-12, 13: The score shall be visible in the CI log of the API job.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for the earlier stories.
- The scenario runs the scheduler around every moment that matters and once an hour, not every 30 s of the week. A wrongly timed reminder is still seen, within the hour.
- The restart runs cut the process off right after a randomly chosen message was accepted, with fixed seeds.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 0 high, 0 medium, 5 low. The reviewer worked out all 30 expected results by hand and agrees with them.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | The architecture says OKR-3 reads the table, not the sender's log | low | patch | Corrected; the PRD was right already |
| 2 | "reminder not sent" is logged even when only saving failed, and the docs name crashes only | low | patch | Neutral message; database errors named in the code and AD-10 |
| 3 | Two of the 10 restart runs crash at the same message | low | patch | 10 different messages |
| 4 | The scenario does not look at the saved rows | low | patch | It now checks how many are saved as sent, and that none is left queued |
| 5 | `sending` is missing in the PRD, and the same-start decision in the story | low | patch | Added |

## Design Notes

- **Database change:** the CHECK list of `reminders.status` gets `sending`. No new table or column.
- **Claim before send:** the scheduler saves `sending` first, then locks the row, checks that it is still `sending`, sends, and saves `sent`. A restarted or second scheduler picks up `queued` rows only.
- **Cancel or move during a send:** this also applies to `sending` rows. It waits for a send in progress, which then stays sent; between the claim and the send it wins.
- **The price:** a crash in the moment between the claim and the send loses that one reminder. The other choice would be a possible duplicate, which E06-REQ-11 forbids. The scenario restarts between steps and right after a send, so this moment has its own test instead.
- **Restarts in tests:** a restart is a new scheduler run on a new database connection, and a crash is the run cut off in the middle. The server process itself is not killed.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped; the log shows the scenario's score
- `alembic check`, and upgrade / downgrade / upgrade on the test database -- expected: no pending changes, no errors
- `npm run api-types` -- expected: no drift
- `npm run e2e` -- expected: all pass
