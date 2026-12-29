---
id: 1
jira: CLIN-6
type: story
title: "Receptionist finds or registers a patient with intake"
parent: epic-patients-intake
covers: [E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-04, E02-REQ-05, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10]
okrs: [OKR-2, OKR-1]
invariants: [INV-5, INV-7, INV-8]
context: [docs/architecture.md, docs/prd.md, docs/brief.md]
after: ["1.1", "2.1"]
refined: true
hitl: true
risk: medium
---

# CLIN-6: Receptionist finds or registers a patient with intake

## Description

A receptionist finds the caller or registers them with the full intake form once, is warned about
a likely duplicate, and goes straight on to booking (UJ-1, UJ-2). A person (the product owner)
runs the timed OKR-1 and OKR-2 checks at release.

## Requirements

- **E02-REQ-01 — Search by name and birth date:** WHEN a receptionist searches by last name and date of birth, the ClinicFlow API shall return the matching patients.
- **E02-REQ-02 — Search by phone:** WHEN a receptionist searches by phone, the ClinicFlow API shall return the matching patients.
- **E02-REQ-03 — Register with intake:** WHEN a receptionist registers a patient with every required intake field, the ClinicFlow API shall create the patient and the intake.
- **E02-REQ-04 — Required fields:** IF a required intake field is missing, THEN the ClinicFlow API shall reject the registration without creating a patient.
- **E02-REQ-05 — No known allergies:** WHEN the allergies field holds "none known", the ClinicFlow API shall accept it as a complete answer.
- **E02-REQ-06 — Duplicate warning:** IF first name, last name and date of birth match an existing patient, THEN the ClinicFlow API shall warn instead of creating.
- **E02-REQ-07 — Register anyway:** WHEN the receptionist confirms the registration after a duplicate warning, the ClinicFlow API shall create the patient.
- **E02-REQ-08 — Search to booking:** WHEN a receptionist picks a patient from the search results, the web app shall open the booking screen for that patient.
- **E02-REQ-09 (OKR-2) — Registration timing:** WHEN the release build is ready, the product owner shall record the median of 3 timed registrations and the duplicates created.
- **E02-REQ-10 (OKR-1) — Booking timing:** WHEN the release build is ready, the product owner shall record the median of 5 timed bookings of a known patient.

## Invariants & Boundaries

- Binding invariants: `INV-5` (role scope), `INV-7` (no patient fields in logs), `INV-8` (server validation)
- Must not change: existing patient columns created by epic-booking (name, date of birth, phone) keep their names; booking behaviour stays as is.
- Intake fields (D-11): required first and last name, date of birth, phone, reason for visit, allergies, emergency contact name and phone; optional email, address, current medications, known conditions.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-01 | Seeded last name + date of birth | That patient returned | API test |
| E02-REQ-02 | Seeded phone | That patient returned | API test |
| E02-REQ-03 | All required fields, no optional ones | 201; patient and intake stored | API test |
| E02-REQ-04 / INV-8 | Each required field left out in turn | 422 each time; patient count unchanged | API test |
| E02-REQ-05 | Allergies = "none known" | 201 | API test |
| E02-REQ-06 | Same first name, last name, date of birth as a seeded patient | Duplicate warning naming the match; no row | API test |
| E02-REQ-07 | Same request with confirmation | 201; two patients now share the name | API test |
| INV-5 | DOCTOR token on the register route | 403 | API test |
| INV-7 | Run the patient tests with log capture | No name, phone, email or date of birth in logs | API test |
| E02-REQ-08 | Search, pick a result, book | Booking screen opens for that patient; booking confirmed | Playwright |
| E02-REQ-09/10 | Product owner times 3 registrations and 5 bookings | Medians and duplicate count written in this story's Notes | Human (hitl) |

Verify: in the browser, find a seeded patient by phone and book them; register a new patient with full intake; then register another with the same name and date of birth and see the warning.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-patients-intake/epic-patients-intake.md, section Requirements
- brief — docs/brief.md, D-10 (duplicate check), D-11 (intake fields)
- architecture — docs/architecture.md, AD-9, AD-11; section Consistency conventions (patient table ownership)
- prd — docs/prd.md, section OKRs

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens; the intake form follows the D-11 field order.
- Human step: at release the product owner runs the timed OKR-1 and OKR-2 checks and records the results here.
