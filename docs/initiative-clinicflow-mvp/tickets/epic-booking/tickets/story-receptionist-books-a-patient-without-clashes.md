---
id: 1
jira: CLIN-4
type: story
title: "Receptionist books a patient without clashes"
parent: epic-booking
covers: [E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07, E04-REQ-08, E04-REQ-09, E04-REQ-11, E04-REQ-12, E04-REQ-13]
okrs: [OKR-1, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-5, INV-6, INV-7, INV-8, INV-10]
context: [docs/architecture.md, docs/prd.md]
after: ["1.1"]
refined: true
hitl: false
risk: high
---

# CLIN-4: Receptionist books a patient without clashes

## Description

A receptionist books one of 20 seeded patients with a doctor, and the database itself refuses a
doctor or patient clash. This proves the one thing v1 must get right (D-13) before anything else
is built on it.

## Requirements

- **E04-REQ-01 — Book:** WHEN a receptionist books a patient with a doctor, a start and a length, the ClinicFlow API shall create a booked appointment.
- **E04-REQ-02 — Visit length:** IF the length is not 15 or 30 minutes, THEN the ClinicFlow API shall reject the booking.
- **E04-REQ-03 — 15-minute grid:** IF the start is not on a 15-minute boundary in clinic time, THEN the ClinicFlow API shall reject the booking.
- **E04-REQ-04 — Doctor busy:** IF the appointment overlaps a booked appointment of the same doctor, THEN the ClinicFlow API shall reject it with HTTP 409 "doctor busy".
- **E04-REQ-05 — Patient busy:** IF the appointment overlaps a booked appointment of the same patient, THEN the ClinicFlow API shall reject it with HTTP 409 "patient busy".
- **E04-REQ-06 — Simultaneous requests:** WHEN two clashing bookings arrive at the same moment, the database shall accept at most one of them.
- **E04-REQ-07 — Inside availability:** IF the appointment falls outside the doctor's availability, THEN the ClinicFlow API shall reject the request.
- **E04-REQ-08 — Audit entry:** WHEN an appointment is created, the appointments service shall write one audit entry in the same transaction.
- **E04-REQ-09 (OKR-3) — Plan reminders:** WHEN an appointment is booked, the appointments service shall call the reminder planning function.
- **E04-REQ-11 — Booking screen:** WHEN a receptionist submits a patient, doctor and start in the web app, the web app shall show the booking or the refusal reason.
- **E04-REQ-12 — Seed patients:** The seed script shall create 20 fictional patients with name, date of birth and phone, running twice without duplicates.
- **E04-REQ-13 — Log check:** The API test suite shall fail when a captured log line contains a seeded patient's name, phone or date of birth.

## Invariants & Boundaries

- Binding invariants: `INV-1` (no doctor clash), `INV-2` (no patient clash), `INV-3` (inside availability), `INV-5` (role scope), `INV-6` (audit trail), `INV-7` (no patient fields in logs), `INV-8` (server validation), `INV-10` (synthetic data)
- Must not change: login and role behaviour from epic-staff-access.
- Availability here = clinic opening hours, Mon–Fri 08:00–17:00 and Sat 09:00–13:00 clinic time (AD-4 build order); the reminder functions are no-ops (AD-10 build order).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E04-REQ-01 | Patient A, Dr. Rahman, Mon 09:00, 15 min | 201; status booked | API test |
| E04-REQ-02 | Length 20 min | 422; no row | API test |
| E04-REQ-03 | Start 09:10 | 422; no row | API test |
| E04-REQ-04 | Patient B, Dr. Rahman, Mon 09:00 | 409 "doctor busy" | API test |
| E04-REQ-05 | Patient A, Dr. Becker, Mon 09:00 | 409 "patient busy" | API test |
| E04-REQ-04 edge | Patient B, Dr. Rahman, Mon 09:15 (touching, not overlapping) | 201 | API test |
| E04-REQ-06 | Two threads book the same doctor and start at once | Exactly one 201, one 409 | API test, real Postgres |
| E04-REQ-07 | Sunday 10:00; Mon 17:00 15 min; Sat 13:00 | 422 or 409 with reason "outside hours"; no row | API test |
| E04-REQ-08 / INV-6 | One successful booking; one refused booking | 1 audit row with ids only; 0 rows for the refused one | API test |
| E04-REQ-09 | Successful booking | Reminder planning function called once with the appointment id | API test (spy) |
| INV-5 | DOCTOR token on the booking route | 403 | API test |
| E04-REQ-12 / INV-10 | Run seed twice | 20 patients, all fictional names from the seed | API test |
| E04-REQ-13 / INV-7 | Run the booking tests with log capture | No seeded name, phone or date of birth in captured logs | API test |
| E04-REQ-11 | Receptionist books in the browser, then repeats the clash | Booking shown; second attempt shows "doctor busy" | Playwright |

Verify: in the browser, book Dr. Rahman Monday 09:00 for patient A, then try Dr. Rahman 09:00 for patient B and patient A 09:00 with Dr. Becker; both are refused with their reason.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-booking/epic-booking.md, section Requirements
- architecture — docs/architecture.md, AD-2 (exclusion constraints), AD-4 (is_bookable, interim opening hours), AD-5 (time), AD-8 (audit), AD-9 (logs), AD-10 (reminder calls), AD-12 (seed), AD-13 (status)
- architecture — docs/architecture.md, section Consistency conventions (patient table ownership, current time)

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): until epic-patients-intake, the patient is picked from a plain list of seeded patients.
- High risk check: run the simultaneous-booking test 20 times in a loop in CI; it never lets two through.
