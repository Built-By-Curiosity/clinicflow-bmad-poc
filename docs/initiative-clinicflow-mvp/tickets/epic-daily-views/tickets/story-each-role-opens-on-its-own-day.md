---
id: 1
jira: CLIN-9
type: story
title: "Each role opens on its own day"
parent: epic-daily-views
covers: [E05-REQ-01, E05-REQ-02, E05-REQ-03, E05-REQ-04, E05-REQ-05, E05-REQ-06, E05-REQ-07, E05-REQ-08]
okrs: []
invariants: [INV-5, INV-7]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: ["2.2", "3.1", "4.1"]
refined: true
hitl: false
risk: low
---

# CLIN-9: Each role opens on its own day

## Description

Each role lands on its own day after login (D-12, UJ-5), so the front desk can book from free slots,
a doctor sees their list, and the manager sees the day's numbers.

## Requirements

- **E05-REQ-01 — Front desk day:** WHEN a receptionist logs in, the web app shall open on today's appointments for all doctors.
- **E05-REQ-02 — Free slots:** The front-desk view shall show each doctor's free 15-minute starts for the day.
- **E05-REQ-03 — Quick actions:** The front-desk view shall offer book, reschedule and cancel for the shown day.
- **E05-REQ-04 — Doctor day:** WHEN a doctor logs in, the web app shall open on that doctor's own appointments for today, with visit type and reason.
- **E05-REQ-05 — Own day only:** IF a doctor requests another doctor's day, THEN the ClinicFlow API shall reject the request with HTTP 403.
- **E05-REQ-06 — Manager day:** WHEN an ADMIN logs in, the web app shall open on today's appointments for all doctors.
- **E05-REQ-07 — Daily counts:** The manager view shall show today's counts of appointments, cancellations, late cancellations and reminders queued.
- **E05-REQ-08 — Clinic-local today:** The daily views shall take "today" as the clinic-local date.

## Invariants & Boundaries

- Binding invariants: `INV-5` (role scope), `INV-7` (no patient fields in logs)
- Must not change: the views only read; booking, availability and audit behaviour stay as is.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E05-REQ-01 | Receptionist logs in; 3 doctors with bookings today | All three doctors' appointments listed | Playwright |
| E05-REQ-02 | Dr. Becker 08:00–17:00, booked 09:00–09:30 | 09:00 and 09:15 not offered; 09:30 offered | API test |
| E05-REQ-03 | Book from a free slot; cancel from the list | Both work from the day view | Playwright |
| E05-REQ-04 | Dr. Rahman logs in | Only her appointments, each with visit type and reason | Playwright |
| E05-REQ-05 | Dr. Rahman's token on Dr. Becker's day | 403 | API test |
| E05-REQ-06/07 | Day with 5 bookings, 2 cancellations, 1 late | Counts 5 / 2 / 1 / reminders queued | API test |
| E05-REQ-08 | Clock at 23:30 clinic time (05:30 UTC next day) | "Today" = the clinic-local date | API test (injected clock) |

Verify: log in as each of the three roles in the browser and see that role's view for today; the manager's counts match the bookings and cancellations made that day.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-daily-views/epic-daily-views.md, section Requirements
- brief — docs/brief.md, D-12 (dashboards)
- architecture — docs/architecture.md, AD-5 (clinic-local day), AD-8 (audit)

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens.
