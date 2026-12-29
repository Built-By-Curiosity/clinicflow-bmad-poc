---
type: epic
title: "Patients and intake"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-2]
okrs: [OKR-2, OKR-1]
invariants: [INV-5, INV-7, INV-8]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: [epic-staff-access, epic-booking]
refined: true
risk: medium
---

# Patients and intake

## Description

Receptionists search for the caller, register a new patient with full intake captured once, and
see a warning when a likely duplicate exists. It extends the minimal patients table that Booking
(E04) created (PRD Epic map, E02).

## Outcome

A receptionist registers a new patient with full intake in 3 minutes or less with no duplicate
records, and books a known patient in 60 seconds or less (OKR-2, OKR-1).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-2 | Time to register a new patient with full intake | Unknown | ≤ 3 min | ≤ 2 min | ≤ 90 s | Human runs 3 timed registrations; median; read at release | 1 |
| OKR-1 | Time to book a known patient, search to confirmed booking | Unknown (paper) | ≤ 60 s | ≤ 45 s | ≤ 30 s | Human runs 5 timed bookings in the browser; median; read at release | 1 |

Counter-metric owned here: duplicate patient records created during the OKR-2 runs = 0.

## Invariants

- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email and date of birth out of every application log.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow API shall reject the request without a data change.

## Requirements

- **E02-REQ-01 — Search by name and birth date:** WHEN a receptionist searches by last name and date of birth, the ClinicFlow API shall return the matching patients. (D-10)
- **E02-REQ-02 — Search by phone:** WHEN a receptionist searches by phone, the ClinicFlow API shall return the matching patients. (D-10)
- **E02-REQ-03 — Register with intake:** WHEN a receptionist registers a patient with every required intake field, the ClinicFlow API shall create the patient and the intake. (D-11)
- **E02-REQ-04 — Required fields:** IF a required intake field is missing, THEN the ClinicFlow API shall reject the registration without creating a patient. (D-11)
- **E02-REQ-05 — No known allergies:** WHEN the allergies field holds "none known", the ClinicFlow API shall accept it as a complete answer. (D-11)
- **E02-REQ-06 — Duplicate warning:** IF first name, last name and date of birth match an existing patient, THEN the ClinicFlow API shall warn instead of creating. (D-10)
- **E02-REQ-07 — Register anyway:** WHEN the receptionist confirms the registration after a duplicate warning, the ClinicFlow API shall create the patient. (D-10: warn, not block)
- **E02-REQ-08 — Search to booking:** WHEN a receptionist picks a patient from the search results, the web app shall open the booking screen for that patient. (UJ-1, UJ-2)
- **E02-REQ-09 (OKR-2) — Registration timing:** WHEN the release build is ready, the product owner shall record the median of 3 timed registrations and the duplicates created.
- **E02-REQ-10 (OKR-1) — Booking timing:** WHEN the release build is ready, the product owner shall record the median of 5 timed bookings of a known patient.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-6) | Receptionist finds or registers a patient with intake | E02-REQ-01..10 | INV-5, INV-7, INV-8 | OKR-2, OKR-1 |

## Done when

- A new patient is registered with full intake; a likely duplicate triggers a warning and can still be registered after confirmation (D-10, D-11).
- A missing required field is refused with no patient created (INV-8).
- Timed runs read at release: registration median ≤ 3 min with 0 duplicates, booking median ≤ 60 s (OKR-2, OKR-1 Passable).
- The captured-log check finds no patient name, phone, email or date of birth (INV-7).

## Boundaries

- Non-goal: editing or merging patient records; patient login; real patient data.
- Non-goal: clinical notes or EMR fields beyond the D-11 intake list.
- Touch point: `patients` table — created minimal by epic-booking; extended here without renaming columns; owner: epic-patients-intake.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E02: Patients and intake)
- brief — docs/brief.md, D-10, D-11
- architecture — docs/architecture.md, AD-9, AD-11; section Consistency conventions (patient table ownership)

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic; the duplicate-match query is chosen in the build plan (spine, Explicitly deferred decisions).
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: an ADMIN may also search and register patients. See the initiative Notes.
