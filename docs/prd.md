---
title: "ClinicFlow — Appointment booking MVP: PRD"
template: prd
label: "Initiative PRD"
version: 1.5.0
status: final
jira: CLIN-1
initiative: initiative-clinicflow-mvp
created: "2026-12-28"
updated: "2026-12-29"
sources:
  - docs/brief.md
  - docs/tickets/inbox/CLIN-1.md
  - CLAUDE.md
---

# ClinicFlow — Appointment booking MVP: PRD

## Table of Contents

- [Problem and users](#problem-and-users) — who, pain, priority
- [OKRs](#okrs) — graded targets, how they are measured, who judges
- [Scope and non-goals](#scope-and-non-goals) — in now, later, never
- [Invariants](#invariants) — rules every epic must keep
- [Shared nouns and seams](#shared-nouns-and-seams) — data every epic shares
- [Journeys](#journeys) — end-to-end flows
- [Capabilities Matrix](#capabilities-matrix) — capability → epic → OKR
- [Epic map](#epic-map) — the six epics and the build order
- [Deferred decisions and risks](#deferred-decisions-and-risks) — open questions, risks

## Problem and users

Readers: the architect, the product owner and coding agents building CLIN-1. Builds on the
approved [product brief](brief.md) (decisions D-1..D-14) and the [CLIN-1 ticket](tickets/inbox/CLIN-1.md).
New product (greenfield); fictional clinic, synthetic data only.

Maple Grove Family Clinic books with a paper diary and a shared spreadsheet. Double-bookings
2–3 times a week send patients away; about 12% of patients don't show; paper intake is typed
in twice; doctors can't see their day. Double-booking is the problem v1 must solve
(**Priority (D-13)**).

| Who | Job | Worst pain today |
| --- | --- | --- |
| Receptionists (2), primary | Find or register the caller, book, reschedule, cancel | Clashes they can't see; re-typing intake |
| Doctors (3) | Run their day; own their availability | No view of the day until the front desk |
| Practice manager (1, ADMIN) | Staff accounts, absence cover, daily counts | No overview |
| Patients (non-users) | Turn up at the right time | Turned away after a clash; no reminder |

## OKRs

These targets grade the **product**. The same measurements are run on every build of
ClinicFlow (including other delivery tracks), so results compare like with like.
**Judges:** the product owner runs the timed tests; their manager reviews the results.

**Objective 1 — Receptionists book quickly, with no clashes.**

| ID | Measure | Today | Passable | Good | Excellent | How measured, when read | Epics |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **OKR-1 — Booking speed** | Time to book a known patient, search to confirmed booking | Unknown (paper) | ≤ 60 s | ≤ 45 s | ≤ 30 s | Human runs 5 timed bookings in the browser; median; read at release | E04, E02 |
| **OKR-2 — Registration speed** | Time to register a new patient with full intake | Unknown | ≤ 3 min | ≤ 2 min | ≤ 90 s | Human runs 3 timed registrations; median; read at release | E02 |

**Objective 2 — Reminders are always right.**

| ID | Measure | Today | Passable | Good | Excellent | How measured, when read | Epics |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **OKR-3 — Reminder accuracy** | Share of scenario appointments whose reminder is correctly timed or correctly skipped, per the mock sender's log | No reminders | 100% of standard bookings | 100% incl. short-notice, reschedule, cancel | Good, and no duplicate reminder after an API restart | One scripted scenario of about 30 appointments; read at release | E06, E04 |

**Counter-metrics**

- **Duplicate patients** (keeps OKR-2 honest): duplicate patient records created during the
  OKR-2 runs = 0.
- **Ghost reminders** (keeps OKR-3 honest): reminders recorded for cancelled appointments = 0.

The no-show rate is not a v1 key result: reminders reach no real patient (D-14).

## Scope and non-goals

**In now:** staff login with roles (ADMIN, DOCTOR, RECEPTIONIST); patient search and registration
with a duplicate warning; digital intake; doctor availability with admin cover; book, reschedule
and cancel with no clash for doctor or patient; per-role daily views; reminders through a mock
sender; audit log of appointment changes.

**Later, and what brings each in:**

- "Arrived" / "no-show" marking (OQ-1) — a pilot with a real email/SMS provider.
- Reminder consent and opt-out (OQ-3) — required before any real provider.
- Real email/SMS provider; no-show measurement — after the PoC succeeds.
- Patient self-booking; more than one site — a product decision after the pilot.

**Never (this product does not become):** payments, insurance or billing; clinical notes, EMR,
HL7/FHIR; diagnosis or decision support; a home for real patient data.

**Expected first-review request, turned down:** a patient login or portal. Patients never log
in to v1.

**Size check:** six epics is ambitious for a PoC. E05 and E06 sit last in the build order; if
time runs short they shrink first, and E01 + E04 (clash-free booking) still ship.

## Invariants

Every epic inherits these. Each is pass or fail.

- **INV-1 — No doctor clash:** IF a booking or reschedule overlaps another booked appointment of
  the same doctor, THEN the ClinicFlow API shall reject the request. (D-7)
- **INV-2 — No patient clash:** IF a booking or reschedule overlaps another booked appointment of
  the same patient, THEN the ClinicFlow API shall reject the request. (D-7)
- **INV-3 — Inside availability:** IF a booking or reschedule falls outside the doctor's
  availability, THEN the ClinicFlow API shall reject the request.
- **INV-4 — Role check:** IF a request has no valid, unexpired token, THEN the ClinicFlow API
  shall reject the request.
- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow
  API shall reject the request.
- **INV-6 — Audit trail:** The ClinicFlow API shall write one audit entry for each appointment
  create, update and cancel.
- **INV-7 — No patient fields in logs:** The ClinicFlow API shall keep patient name, phone, email
  and date of birth out of every application log.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow
  API shall reject the request without a data change.
- **INV-9 — Hashed passwords:** The ClinicFlow API shall store staff passwords only as bcrypt
  hashes.
- **INV-10 — Synthetic data:** The ClinicFlow seed data shall contain only fictional people.

## Shared nouns and seams

| Noun | What it is | Major states | Record held in |
| --- | --- | --- | --- |
| Staff user | A person who logs in, with one role | active, disabled | ClinicFlow DB |
| Doctor | A staff user with role DOCTOR who can be booked | — | ClinicFlow DB |
| Patient | A person who is booked; never logs in | — | ClinicFlow DB |
| Intake | The patient's intake answers (D-11) | current | ClinicFlow DB |
| Availability | When a doctor can be booked | — | ClinicFlow DB |
| Appointment | Patient + doctor + start + length (15 or 30 min, D-8) | booked, cancelled (late flag, D-6) | ClinicFlow DB |
| Reminder | One planned message per appointment and channel | queued, sending, sent, cancelled | ClinicFlow DB |
| Audit entry | Who changed which appointment, when (ids only) | append-only | ClinicFlow DB |

```mermaid
erDiagram
  STAFF_USER ||--o| DOCTOR : "is"
  DOCTOR ||--o{ AVAILABILITY : "sets"
  DOCTOR ||--o{ APPOINTMENT : "sees"
  PATIENT ||--|| INTAKE : "has"
  PATIENT ||--o{ APPOINTMENT : "books"
  APPOINTMENT ||--o{ REMINDER : "triggers"
  APPOINTMENT ||--o{ AUDIT_ENTRY : "is audited by"
  STAFF_USER ||--o{ AUDIT_ENTRY : "acts in"
```

```mermaid
stateDiagram-v2
  [*] --> booked : book (E04)
  booked --> booked : reschedule (E04, reminder replaced)
  booked --> cancelled : cancel with reason (E04)
  cancelled --> [*]
```

**Seams**

| System | What crosses | Owner of the other side |
| --- | --- | --- |
| Mock email/SMS sender | Reminder messages out; a send record back | ClinicFlow (mock); a real provider later (OQ-3 gate) |
| Web app ↔ API | JSON over HTTP; types generated from the API's OpenAPI spec | ClinicFlow (both sides) |

## Journeys

- **UJ-1 — Book a known patient:** a receptionist takes a call → searches the patient (E02) →
  picks a free slot of a doctor (E03, E04) → confirms; a clash is refused (E04) → reminders are
  queued (E06).
- **UJ-2 — Register and book a new patient:** a receptionist searches, finds no match → registers
  the patient, sees a warning if a likely duplicate exists → captures intake once (E02) → books a
  30-minute new-patient visit (E04).
- **UJ-3 — Reschedule or cancel:** a receptionist finds the appointment → moves it (clash check
  again; reminder replaced) or cancels it with a reason (late flag when under 24 h) (E04, E06).
- **UJ-4 — Set availability:** Dr. Lucia Moreno sets her hours (E03); when she is off sick, the
  practice manager blocks her day (E03).
- **UJ-5 — See the day:** each role opens on its own day: front desk all doctors, a doctor their
  own list, the manager everything plus counts (E05).

```mermaid
flowchart LR
  A[Call or walk-in] --> B{Patient found?}
  B -- yes --> D[Pick free slot]
  B -- no --> C[Register + intake] --> D
  D --> E{Clash for doctor or patient?}
  E -- yes --> D
  E -- no --> F[Booked + audited] --> G[Reminders queued]
```

## Capabilities Matrix

| ID | Capability | Owning Epics | OKRs Moved |
| --- | --- | --- | --- |
| CAP-1 | **Staff access:** login and role scope | E01 | — (enables all) |
| CAP-2 | **Patient records:** search, registration, duplicate warning, intake | E02 | OKR-2, OKR-1 |
| CAP-3 | **Availability:** doctor hours and admin cover | E03 | OKR-1 |
| CAP-4 | **Clash-free booking:** book, reschedule, cancel, audit | E04 | OKR-1, OKR-3 |
| CAP-5 | **Daily views:** per-role day | E05 | — |
| CAP-6 | **Reminders:** schedule, replace, skip, record via mock sender | E06 | OKR-3 |

## Epic map

Build order: **E01 → E04 → E02 → E03 → E05 → E06.** E01 comes first because every route needs
a role check (INV-4, INV-5). E04 comes second because clash-free booking is the one thing v1 must
get right (D-13) and the riskiest; it starts on seeded synthetic patients, doctors and hours.

### E01: Staff access

CAP-1. The manager creates staff accounts; each role logs in and gets only its routes. Done when a
receptionist logs in and is refused an admin-only action. Moves no OKR; every epic needs it.

Saved for this epic: three roles only (ADMIN, DOCTOR, RECEPTIONIST); tokens expire.

### E04: Booking

CAP-4. Receptionists book, reschedule and cancel. Done when a booking that clashes for the doctor
or for the patient is refused, and every change has an audit entry. Moves OKR-1, OKR-3. Needs E01;
uses seeded data until E02 and E03 land.

Saved for this epic: cancellation needs a reason (D-5); late = under 24 h, cancellations only (D-6,
OQ-5); visit 15 or 30 min as one appointment (D-8); walk-ins are normal bookings (D-9); a
reschedule ignores its own old slot in the clash check (OQ-5).

Added by the owner during the build: a booking cannot start in the past (2026-12-29, CLIN-4); an
appointment that has started can be neither rescheduled nor cancelled (2026-12-30, CLIN-5).

### E02: Patients and intake

CAP-2. Receptionists search, register and capture intake once. Done when a new patient is
registered with intake and a likely duplicate triggers a warning. Moves OKR-2, OKR-1. Needs E01.

Saved for this epic: search by last name + date of birth or by phone; warn, don't block, on same
first name + last name + date of birth (D-10); intake fields as in D-11.

Added by the owner during the build: booking starts from the search, and there is no list of all
patients; a birth date before 1900 is refused as a typing mistake (2026-12-30, CLIN-6).

### E03: Availability

CAP-3. Doctors set their own hours; the manager can edit any doctor's hours. Done when a doctor
sets hours and a booking outside them is refused. Moves OKR-1. Needs E01; E04 then reads real hours.

Saved for this epic: doctor edits own (D-3); ADMIN covers absences (D-4).

Added by the owner during the build: a doctor without weekly hours cannot be booked (2026-12-30,
CLIN-7); time off can be removed, and appointments left outside a doctor's availability are listed both
where hours are changed and on the Appointments page (2026-12-30, CLIN-8).

### E05: Daily views

CAP-5. Each role opens on its own day. Done when each of the three roles sees the view in D-12.
Moves no OKR directly. Needs E01, E04.

Saved for this epic: admin counts = appointments, cancellations, late cancellations, reminders
queued (D-12).

Added by the owner during the build (2026-12-30, CLIN-9): the reason a doctor sees is the one given at
registration, labelled so; the counts are of the appointments scheduled for the day.

### Appearance (all screens)

Added by the owner after the build (2026-12-30, CLIN-12): all staff screens share one clear look. The current page,
the main action, and success, warning and refusal messages can be told apart at a glance, and not by colour alone. Target
widths are a desktop (1280 px) and a tablet (768 px); phones are not a target. This changes no behaviour, text or
requirement of E01 to E06.

### E06: Reminders

CAP-6. Reminders are planned, replaced and skipped by rule and recorded by the mock sender. Done
when the OKR-3 scenario reads 100%. Moves OKR-3. Needs E04.

Saved for this epic: 24 h before (D-1); 2 h before when booked 2–24 h ahead (D-2); none under 2 h
(OQ-2); email and SMS, SMS only without email (OQ-4); a reschedule replaces the reminder (OQ-5), but a
change of doctor or length alone does not, and brings no second one (2026-12-30, CLIN-11).

**Least certain:** E06 — reminder timing has the most edge cases (short notice, reschedule,
restart).

## Deferred decisions and risks

Brief open questions, resolved 2026-12-29. The owner asked for the minimal design and
delegated the choice to the PM; the owner may overturn any of them at the PRD gate.

| ID | Question (from the [brief](brief.md#open-questions)) | Resolution | Revisit when |
| --- | --- | --- | --- |
| OQ-1 | "Arrived" / "no-show" marking in v1? | Not in v1. Appointment status must accept new values later without redesign. | A pilot with a real email/SMS provider starts |
| OQ-2 | Reminder when booked less than 2 h ahead? | No reminder. Booked ≥24 h ahead: 24 h before (D-1); 2–24 h ahead: 2 h before (D-2); <2 h ahead: none. | — |
| OQ-3 | Reminder opt-out or preferred channel? | Not in v1 (mock sender only). **Gate:** no real provider until consent and opt-out handling is designed and approved. | Before any real provider |
| OQ-4 | Patient with no email? | SMS only; the email reminder is skipped without error. | — |
| OQ-5 | Rescheduling? | The pending reminder is replaced by one for the new time, by the OQ-2 rule. A reschedule is not flagged late; D-6 covers cancellations only. The audit log keeps every reschedule. | Clinic asks for a late-reschedule report |

Still open:

| ID | Decision | Owner | Needed by |
| --- | --- | --- | --- |
| OQ-6 | How availability is modelled (weekly hours vs. blocks) and how the clash rule is enforced | Architect | Phase 3 |
| OQ-7 | Clinic time zone and daylight-saving handling for reminder times (`America/Chicago`) | Architect | Phase 3 |
| OQ-8 | How each epic splits into stories | Product owner | Phase 4 |

**Risks to the whole**

| Risk | What is being done |
| --- | --- |
| Two receptionists book the same slot at the same moment; an app-only check lets both through | INV-1/INV-2 must hold under concurrent requests; the architect enforces them in the database (OQ-6) |
| Six epics overrun the PoC | Build order puts E05/E06 last so they can shrink first |
| Patient data leaks through logs or errors | INV-7; the shared test suite searches logs for synthetic patient names |
