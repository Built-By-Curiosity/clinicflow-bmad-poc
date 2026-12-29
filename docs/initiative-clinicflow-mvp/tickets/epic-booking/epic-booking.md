---
type: epic
title: "Booking"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-4]
okrs: [OKR-1, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-5, INV-6, INV-7, INV-8, INV-10]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: [epic-staff-access]
refined: true
risk: high
---

# Booking

## Description

Receptionists book, reschedule and cancel appointments, and the database refuses any clash for the
doctor or the patient, even for simultaneous requests. It runs on seeded synthetic patients and the
clinic's opening hours until Patients (E02) and Availability (E03) land (PRD Epic map, E04).

## Outcome

A receptionist books a patient with no doctor or patient clash, and every booking, reschedule and
cancel leaves one audit entry (OKR-1, INV-1, INV-2, INV-6).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Time to book a known patient, search to confirmed booking | Unknown (paper) | ≤ 60 s | ≤ 45 s | ≤ 30 s | Human runs 5 timed bookings in the browser; median; read at release | 1 (screen); timed in epic-patients-intake story 1 |
| OKR-3 | Share of scenario appointments whose reminder is correctly timed or correctly skipped | No reminders | 100% of standard bookings | 100% incl. short-notice, reschedule, cancel | Good, and no duplicate reminder after an API restart | Scripted scenario; read at release | 1, 2 (reminder calls); measured in epic-reminders |

## Invariants

- **INV-1 — No doctor clash:** IF a booking or reschedule overlaps another booked appointment of the same doctor, THEN the ClinicFlow API shall reject the request.
- **INV-2 — No patient clash:** IF a booking or reschedule overlaps another booked appointment of the same patient, THEN the ClinicFlow API shall reject the request.
- **INV-3 — Inside availability:** IF a booking or reschedule falls outside the doctor's availability, THEN the ClinicFlow API shall reject the request.
- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-6 — Audit trail:** The ClinicFlow API shall write one audit entry for each appointment create, update and cancel.
- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email and date of birth out of every application log.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow API shall reject the request without a data change.
- **INV-10 — Synthetic data:** The ClinicFlow seed data shall contain only fictional people.

## Requirements

- **E04-REQ-01 — Book:** WHEN a receptionist books a patient with a doctor, a start and a length, the ClinicFlow API shall create a booked appointment.
- **E04-REQ-02 — Visit length:** IF the length is not 15 or 30 minutes, THEN the ClinicFlow API shall reject the booking. (D-8)
- **E04-REQ-03 — 15-minute grid:** IF the start is not on a 15-minute boundary in clinic time, THEN the ClinicFlow API shall reject the booking. (AD-5)
- **E04-REQ-04 — Doctor busy:** IF the appointment overlaps a booked appointment of the same doctor, THEN the ClinicFlow API shall reject it with HTTP 409 "doctor busy". (AD-2)
- **E04-REQ-05 — Patient busy:** IF the appointment overlaps a booked appointment of the same patient, THEN the ClinicFlow API shall reject it with HTTP 409 "patient busy". (AD-2)
- **E04-REQ-06 — Simultaneous requests:** WHEN two clashing bookings arrive at the same moment, the database shall accept at most one of them. (AD-2)
- **E04-REQ-07 — Inside availability:** IF the appointment falls outside the doctor's availability, THEN the ClinicFlow API shall reject the request. (AD-4; clinic opening hours until E03)
- **E04-REQ-08 — Audit entry:** WHEN an appointment is created, rescheduled or cancelled, the appointments service shall write one audit entry in the same transaction. (AD-8)
- **E04-REQ-09 (OKR-3) — Plan reminders:** WHEN an appointment is booked or rescheduled, the appointments service shall call the reminder planning function. (AD-10)
- **E04-REQ-10 (OKR-3) — Cancel reminders:** WHEN an appointment is cancelled, the appointments service shall call the reminder cancelling function. (AD-10)
- **E04-REQ-11 — Booking screen:** WHEN a receptionist submits a patient, doctor and start in the web app, the web app shall show the booking or the refusal reason. (OKR-1)
- **E04-REQ-12 — Seed patients:** The seed script shall create 20 fictional patients with name, date of birth and phone, running twice without duplicates. (AD-12)
- **E04-REQ-13 — Log check:** The API test suite shall fail when a captured log line contains a seeded patient's name, phone or date of birth. (AD-9)
- **E04-REQ-14 — Reschedule:** WHEN a receptionist reschedules an appointment, the ClinicFlow API shall move it after the same clash and availability checks.
- **E04-REQ-15 — Own slot ignored:** WHEN the clash check runs for a reschedule, the ClinicFlow API shall ignore the appointment's own current slot. (OQ-5)
- **E04-REQ-16 — Cancel needs reason:** IF a cancellation has no reason, THEN the ClinicFlow API shall reject it. (D-5)
- **E04-REQ-17 — Cancel:** WHEN a receptionist cancels an appointment with a reason, the ClinicFlow API shall set its status to cancelled.
- **E04-REQ-18 — Late cancellation:** WHEN a cancellation happens less than 24 h before the start, the ClinicFlow API shall flag the cancellation late. (D-6)
- **E04-REQ-19 — Reschedule never late:** The ClinicFlow API shall never flag a reschedule late. (OQ-5)
- **E04-REQ-20 — Change screens:** WHEN a receptionist reschedules or cancels in the web app, the web app shall show the result or its refusal reason.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-4) | Receptionist books a patient without clashes | E04-REQ-01..13 | INV-1, INV-2, INV-3, INV-5, INV-6, INV-7, INV-8, INV-10 | OKR-1, OKR-3 |
| **2** (CLIN-5) | Receptionist reschedules or cancels | E04-REQ-08..10, E04-REQ-14..20 | INV-1, INV-2, INV-3, INV-5, INV-6, INV-8 | OKR-3 |

## Done when

- A booking that clashes for the doctor or for the patient is refused with HTTP 409, and of two simultaneous clashing bookings exactly one succeeds (INV-1, INV-2).
- A booking outside the clinic opening hours is refused (INV-3).
- Every create, reschedule and cancel has exactly one audit entry holding ids only (INV-6, INV-7).
- A cancel under 24 h before the start is flagged late; a reschedule never is (D-6, OQ-5).
- The captured-log check finds no seeded patient name, phone or date of birth (INV-7).

## Boundaries

- Non-goal: patient search and registration (epic-patients-intake), per-doctor hours (epic-availability), real reminders (epic-reminders).
- Non-goal: "arrived" / "no-show" status (OQ-1); a separate walk-in queue (D-9: walk-ins are normal bookings).
- Touch point: `availability.is_bookable()` — called in the booking transaction; owner: epic-availability.
- Touch point: `reminders.plan_for_appointment()` / `reminders.cancel_for_appointment()` — no-ops until epic-reminders; owner: epic-reminders.
- Touch point: minimal `patients` table (name, date of birth, phone) — created here inside the `patients` module; owner: epic-patients-intake.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E04: Booking)
- architecture — docs/architecture.md, AD-2, AD-4, AD-5, AD-8, AD-9, AD-10, AD-12, AD-13

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: an ADMIN may also do every receptionist action (book, reschedule, cancel); the PRD names receptionists only. See the initiative Notes.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: a reschedule may change the start, the length and the doctor; the PRD does not say. See the initiative Notes.
