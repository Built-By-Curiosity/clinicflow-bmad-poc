---
type: initiative
title: "ClinicFlow — Appointment booking MVP (CLIN-1)"
jira: CLIN-1
okrs: [OKR-1, OKR-2, OKR-3]
sources:
  - docs/prd.md
  - docs/brief.md
  - docs/tickets/inbox/CLIN-1.md
companions:
  - docs/prd.md
  - docs/architecture.md
risk: high
---

# ClinicFlow — Appointment booking MVP (CLIN-1)

## Description

Maple Grove Family Clinic (fictional) moves from a paper diary to ClinicFlow: staff log in by role,
receptionists find or register patients and book, reschedule or cancel with no clash, doctors own
their hours, each role sees its day, and patients get reminders through a mock sender. Derived from
the approved [PRD](../prd.md) and [architecture spine](../architecture.md).

## Outcome

Receptionists book a known patient in 60 s or less with no doctor or patient clash, and every
reminder in the scripted scenario is correctly timed or correctly skipped (OKR-1, OKR-3).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Children |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Time to book a known patient, search to confirmed booking | Unknown (paper) | ≤ 60 s | ≤ 45 s | ≤ 30 s | Human runs 5 timed bookings in the browser; median; read at release | E04, E02, E03 |
| OKR-2 | Time to register a new patient with full intake | Unknown | ≤ 3 min | ≤ 2 min | ≤ 90 s | Human runs 3 timed registrations; median; read at release | E02 |
| OKR-3 | Share of scenario appointments whose reminder is correctly timed or correctly skipped, per the mock sender's log | No reminders | 100% of standard bookings | 100% incl. short-notice, reschedule, cancel | Good, and no duplicate reminder after an API restart | One scripted scenario of about 30 appointments; read at release | E06, E04 |

Counter-metrics: duplicate patient records created during the OKR-2 runs = 0 (owner E02); reminders
recorded for cancelled appointments = 0 (owner E06).

## Capabilities

| ID | Capability / Workstream | Owning Children | OKRs Moved |
| --- | --- | --- | --- |
| CAP-1 | Staff access: login and role scope | E01 | — (enables all) |
| CAP-2 | Patient records: search, registration, duplicate warning, intake | E02 | OKR-2, OKR-1 |
| CAP-3 | Availability: doctor hours and admin cover | E03 | OKR-1 |
| CAP-4 | Clash-free booking: book, reschedule, cancel, audit | E04 | OKR-1, OKR-3 |
| CAP-5 | Daily views: per-role day | E05 | — |
| CAP-6 | Reminders: schedule, replace, skip, record via mock sender | E06 | OKR-3 |

## Invariants

- **INV-1 — No doctor clash:** IF a booking or reschedule overlaps another booked appointment of the same doctor, THEN the ClinicFlow API shall reject the request.
- **INV-2 — No patient clash:** IF a booking or reschedule overlaps another booked appointment of the same patient, THEN the ClinicFlow API shall reject the request.
- **INV-3 — Inside availability:** IF a booking or reschedule falls outside the doctor's availability, THEN the ClinicFlow API shall reject the request.
- **INV-4 — Role check:** IF a request has no valid, unexpired token, THEN the ClinicFlow API shall reject the request.
- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-6 — Audit trail:** The ClinicFlow API shall write one audit entry for each appointment create, update and cancel.
- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email and date of birth out of every application log.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow API shall reject the request without a data change.
- **INV-9 — Hashed passwords:** The ClinicFlow API shall store staff passwords only as bcrypt hashes.
- **INV-10 — Synthetic data:** The ClinicFlow seed data shall contain only fictional people.

## Done when

- A receptionist logs in and is refused an admin-only action; a test proves every non-public route has a role check (INV-4, INV-5).
- A booking or reschedule that clashes for the doctor or the patient is refused, including two simultaneous requests, and every change has one audit entry (INV-1, INV-2, INV-6).
- The median of 5 timed bookings is ≤ 60 s and of 3 timed registrations ≤ 3 min, with 0 duplicate patients created (OKR-1, OKR-2 Passable).
- The scripted reminder scenario reads 100% for standard bookings with 0 ghost reminders (OKR-3 Passable).
- A captured-log check over the shared test suite finds no synthetic patient name, phone, email or date of birth (INV-7).

## Boundaries

- Non-goal: payments, insurance, billing; clinical notes, EMR, HL7/FHIR; diagnosis or decision support; real patient data.
- Non-goal: patient login or portal; patients never log in to v1.
- Non-goal: "arrived" / "no-show" marking (OQ-1), reminder consent and opt-out (OQ-3), a real email/SMS provider.
- Touch point: mock email/SMS sender — reminder messages out, send record back; owner: E06.

## References

- prd — docs/prd.md, sections Capabilities Matrix and Epic map
- architecture — docs/architecture.md, sections Invariants and decisions (AD-1..AD-14) and Capability map
- brief — docs/brief.md, decisions D-1..D-14
- ticket — docs/tickets/inbox/CLIN-1.md

## Notes

- Decision: 2026-12-29 — Epic split adopted verbatim from the PRD Epic map, in its build order. Added prerequisites the spine implies: epic-patients-intake waits on epic-booking (minimal patients table); epic-daily-views waits on epic-patients-intake (visit reason) and epic-availability (free slots).
- Decision: 2026-12-29 — OQ-8 settled: 10 stories (E01 2, E04 2, E02 1, E03 2, E05 1, E06 2), each an end-to-end journey; all detailed at inception.
- Decision: 2026-12-29 — UX design skipped for the PoC (owner); builders use plain functional screens and choose layout and states.
- Decision: 2026-12-30 — After the ten stories, the owner asked for one shared look for all screens (CLIN-12, appearance only). This replaces "plain functional screens" above; there is still no separate UX design.
- Decision: 2026-12-29 — No epic PRDs or epic architecture documents: the PRD, brief and spine settle each epic; columns and payloads are chosen in each story's build plan.
- Decision: 2026-12-29 — Story keys CLIN-2..CLIN-11 under CLIN-1 (one branch, PR and metrics row each); story files stay in this ticket tree, not docs/stories/.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: an ADMIN may also do every receptionist action (search, register, book, reschedule, cancel); the PRD names receptionists only.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: a reschedule may change the start, the length and the doctor; the PRD does not say.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: staff log in with email and password.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: until epic-reminders lands, the manager's reminders-queued count reads 0 through a reminders-service function (the AD-10 pattern).
