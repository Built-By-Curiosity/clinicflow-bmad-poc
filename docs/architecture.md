---
title: "ClinicFlow — Architecture spine"
template: arch-spine
label: "Architecture Spine"
version: 1.0.0
status: final
jira: CLIN-1
initiative: initiative-clinicflow-mvp
created: "2026-12-29"
updated: "2026-12-29"
sources:
  - docs/prd.md
  - docs/brief.md
  - CLAUDE.md
  - apps/api (baseline code)
  - apps/web, packages/api-types, .github/workflows/ci.yml
---

# ClinicFlow — Architecture spine

## Table of Contents

- [Context and inherited invariants](#context-and-inherited-invariants) — PRD targets and rules this design must clear
- [Coupling radar](#coupling-radar) — cross-epic signals from the PRD's saved notes
- [Design paradigm and boundaries](#design-paradigm-and-boundaries) — one modular monolith, layers, ownership
- [Invariants and decisions](#invariants-and-decisions) — AD-1..AD-14
- [Consistency conventions](#consistency-conventions) — naming, ids, time, errors, logging
- [Stack](#stack) — pinned versions
- [Structural seed and operations](#structural-seed-and-operations) — environments, scaffold, ERD
- [Contract index](#contract-index) — shared contracts and where they live
- [Capability map](#capability-map) — epic → module → decisions
- [Explicitly deferred decisions](#explicitly-deferred-decisions) — left to each epic's design
- [Open questions](#open-questions)

## Context and inherited invariants

Builds on the approved [PRD](prd.md) for initiative `initiative-clinicflow-mvp` (Jira CLIN-1) and
the [brief](brief.md). Greenfield product on an existing baseline (FastAPI app factory, settings,
sync SQLAlchemy session, Alembic, JSON logger, rolled-back Postgres test fixtures, CI).

| Must clear | Bound |
| --- | --- |
| Booking speed (OKR-1) | Passable ≤ 60 s, Good ≤ 45 s (human-timed) |
| Registration speed (OKR-2) | Passable ≤ 3 min, Good ≤ 2 min |
| Reminder accuracy (OKR-3) | Passable 100% standard; Good 100% incl. short-notice, reschedule, cancel |
| Invariants | INV-1..INV-10, notably no doctor clash (INV-1), no patient clash (INV-2), inside availability (INV-3), role check (INV-4, INV-5), audit trail (INV-6), no patient fields in logs (INV-7) |

Load: one site, ~60 appointments/day, 6 staff. Response time is not a constraint at this scale;
the OKR-1/OKR-2 bounds are about screen flow, not server speed.

## Coupling radar

Cross-epic signals swept from the PRD's "Saved for this epic" notes:

| Signal | Epics touching it | Settled by |
| --- | --- | --- |
| Who may do what (roles on every route) | all | AD-6, AD-7 |
| Appointment lifecycle drives reminders (book, reschedule, cancel) | E04, E06 | AD-10 |
| Availability gates booking | E03, E04 | AD-3, AD-4 |
| Clinic-local time vs stored time (24 h / 2 h rules, daily views) | E03, E04, E05, E06 | AD-5 |
| Audit of appointment changes | E04 (writes), E05 (counts) | AD-8 |
| Patient fields must never reach logs | E02, E04, E06 | AD-9 |
| Seeded data before E02/E03 land | E04 | AD-12 |

## Design paradigm and boundaries

**One modular monolith**: one FastAPI process, one PostgreSQL database, one React app. Each epic
owns one module; modules talk through service functions, never through each other's tables.

| Module (apps/api/src/clinicflow_api/…) | Owns | Epic |
| --- | --- | --- |
| `auth` | Staff user, password hash, token, role dependency | E01 |
| `patients` | Patient, intake, duplicate search | E02 |
| `availability` | Doctor weekly hours, time off, "is this slot bookable" | E03 |
| `appointments` | Appointment, clash rules, audit entry | E04 |
| `dashboard` | Read-only daily views and counts | E05 |
| `reminders` | Reminder rows, scheduler, mock sender | E06 |

```mermaid
flowchart TD
  web[apps/web React] -->|HTTP + generated types| routes
  subgraph api[apps/api FastAPI]
    routes[routes per module] --> services[services per module]
    services --> models[SQLAlchemy models]
    services --> auth_dep[auth.require_roles]
  end
  models --> db[(PostgreSQL)]
  services -->|appointment changed| rem[reminders service]
  rem --> mock[mock sender]
```

Dependency direction: routes → services → models. `appointments` calls `availability` and
`reminders` services; nothing calls `appointments` except routes and `dashboard` (read-only).
`reminders` reads the appointment and its latest audit entry from the tables, because its calls carry an id only.

Telemetry for the OKRs: OKR-1/OKR-2 are human-timed (no code); OKR-3 reads the mock
sender's log after the scripted scenario.

## Invariants and decisions

### AD-1 — One modular monolith [ADOPTED]
- **Binds:** all
- **Prevents:** epics creating their own services, databases or ports.
- **Rule:** every epic adds a module under `clinicflow_api/` and a router included in `main.create_app`.
- **Why:** 6 staff and ~60 bookings a day; one process is enough and keeps transactions simple.

### AD-2 — Clashes are refused by the database
- **Binds:** E04 (and anything that writes appointments)
- **Prevents:** two receptionists booking the same doctor or patient at the same moment (INV-1, INV-2).
- **Rule:** the `appointments` table has two PostgreSQL exclusion constraints (extension `btree_gist`):
  no two `booked` rows share a doctor with overlapping time ranges, and no two `booked` rows share a
  patient with overlapping time ranges. The API turns a constraint violation into HTTP 409 with a
  plain reason ("doctor busy" / "patient busy"). A pre-check may give a friendlier message, but the
  constraint is the guard. The service locks the doctor row, then the patient row, before writing (a move locks
  the old and the new doctor, in id order):
  without that, two simultaneous clashing requests can end in a deadlock error (CLIN-4). A change to an
  existing appointment locks its row first (CLIN-5).
- **Why:** an application-only check passes two simultaneous requests; the constraint cannot be raced.
  Available in PostgreSQL 16 (CI) and 18 (dev).

### AD-3 — Availability = weekly hours + time off
- **Binds:** E03, E04
- **Prevents:** E03 and E04 modelling availability differently (OQ-6).
- **Rule:** a doctor has weekly hours (weekday, local start time, local end time; several rows per
  day allowed) and time-off blocks (start, end). A slot is bookable when it sits inside the weekly
  hours of that local date and outside every time-off block. No slot rows are pre-generated.
- **Why:** matches how a clinic states hours ("Mon–Fri 8–5"); an ADMIN covering a sick day (D-4) is one
  time-off block. Confirmed by the owner 2026-12-29.

### AD-4 — Inside-availability is checked in the booking transaction
- **Binds:** E04
- **Prevents:** bookings outside a doctor's hours (INV-3).
- **Rule:** `appointments` calls `availability.is_bookable()` inside the same transaction that inserts
  or moves the appointment. Changing hours never cancels existing appointments; E03 lists any that
  fall outside new hours.
- **Built (CLIN-7):** `availability.is_bookable()` reads the doctor's weekly hours; a visit must fit inside one
  range. A doctor without hours cannot be booked (owner, 2026-12-30). Saving hours locks the doctor's row,
  as booking does. Time off (CLIN-8) is checked in the same call; the signature stays.
- **Why:** an exclusion constraint cannot express "inside weekly hours"; a hours edit racing a booking
  is negligible at this scale.

### AD-5 — Time: store UTC, think in clinic time
- **Binds:** all
- **Prevents:** reminders an hour off around daylight-saving changes; daily views cut at the wrong
  midnight (OQ-7).
- **Rule:** every stored instant is `timestamptz` (UTC). One setting `CLINIC_TZ=America/Chicago`,
  read by the API and the web app.
  Weekly hours are local wall-clock times, turned into instants per date with Python `zoneinfo`.
  "Today" in views is the clinic's local date. Appointments start on a 15-minute grid in local time.
  Reminder due time = appointment start minus exactly 24 h or 2 h (an elapsed duration).
- **Why:** UTC storage avoids ambiguity; `zoneinfo` handles daylight saving. On the two
  daylight-saving nights a 24 h reminder lands one wall-clock hour earlier or later than "same time
  yesterday" — acceptable. The 15-minute grid and the elapsed-24 h rule were confirmed by the owner 2026-12-29.

### AD-6 — Login: short-lived bearer token
- **Binds:** E01, all routes
- **Prevents:** each epic inventing its own session handling.
- **Rule:** `POST /auth/login` returns a JWT (PyJWT, HS256, `JWT_SECRET`) holding staff id and role,
  valid 8 hours, no refresh token; the web app keeps it in memory and sends `Authorization: Bearer`.
  Expired → 401 → login screen. A disabled account's token works until it expires, except that creating
  and disabling staff accounts first checks that the ADMIN is still active (CLIN-3).
- **Why:** simplest correct option for a staff-only PoC; 8 h covers one clinic day.
  Confirmed by the owner 2026-12-29.

### AD-7 — Role check on every route, proven by a test
- **Binds:** all
- **Prevents:** a route shipped without a role check (INV-4, INV-5).
- **Rule:** every router uses the dependency `require_roles(...)`; only `/health` and `/auth/login`
  are public. A test walks every registered route and fails if any other route lacks the dependency.
  FastAPI's own docs pages (`/docs`, `/redoc`, `/openapi.json`) are served only when
  `APP_ENV=development`.
- **Why:** turns the safety rule into a build failure instead of a review item.

### AD-8 — Audit entry in the same transaction
- **Binds:** E04, E05
- **Prevents:** an appointment change without an audit entry, or an entry for a change that rolled back
  (INV-6).
- **Rule:** the appointments service writes `audit_entries` (actor id, action, appointment id, time,
  changed field names) in the same transaction. Ids only — no patient fields. The cancellation reason
  is free text, so it stays on the appointment. Code never updates or
  deletes audit rows.

### AD-9 — Patient fields never reach logs [ADOPTED]
- **Binds:** all
- **Prevents:** INV-7 breaches.
- **Rule:** log calls take ids only; unexpected errors are caught in a middleware that logs the
  exception type and place only, so the server never prints the message (CLIN-4); patient fields never
  go in a URL, because the server logs every request line;
  validation errors are returned to the client, never logged. The shared test suite captures logs
  during the scenario and fails on any synthetic patient name, phone or date of birth.

### AD-10 — Reminders: outbox rows + in-process scheduler
- **Binds:** E04, E06
- **Prevents:** reminders lost, duplicated, or left pointing at an old time (OKR-3).
- **Rule:** on book or reschedule, the appointments service (same transaction) cancels any queued
  reminders of that appointment and inserts new `reminders` rows (one per channel; rule OQ-2/OQ-4)
  with a due time. Cancel sets them `cancelled`. A background task in the API process wakes every
  30 s, claims due `queued` rows with `SELECT … FOR UPDATE SKIP LOCKED` by saving them as `sending`, calls
  the mock sender, and marks them `sent` with the sent time.
- **Build order:** E04 calls `reminders.plan_for_appointment()` and `reminders.cancel_for_appointment()`
  from day one; until E06 lands both are no-ops. E06 adds the `reminders` table, the real functions and
  the scheduler, without changing E04's calls.
- **Built (CLIN-10):** the scheduler starts with the server (`app_factory`), not with `create_app`, so tests and
  the type export send nothing. Each reminder is sent in its own transaction; one that fails stays queued
  for the next run. One that is overdue because the API was off is sent late while the appointment has not
  started, and is cancelled after that (owner, 2026-12-30).
- **At most once (CLIN-11):** a claimed reminder is never picked up again, so after a crash or a database error in
  the middle of a send it stays `sending`: it is not sent twice, but it may not have been sent at all. One that the sender
  refuses goes back to `queued`. A cancellation or move also covers `sending` rows: it wins between the claim
  and the send, and waits for a send in progress.
- **Same start (CLIN-11):** a change of doctor or length alone neither replaces nor adds reminders (owner,
  2026-12-30).
- **Correctly timed (OKR-3):** a reminder is recorded `sent` no earlier than its due time and no later
  than 60 s after it. The scheduler and planner take the current time from an injectable clock, so the
  OKR-3 scenario runs in seconds, not days.
- **Why:** no queue broker for 60 appointments a day; the saved claim prevents double sends after a
  restart, and the row lock with two API workers (OKR-3 Excellent). Confirmed by the owner 2026-12-29.

### AD-11 — Layering and transactions [ADOPTED]
- **Binds:** all
- **Prevents:** business rules hiding in routes; half-finished writes.
- **Rule:** routes validate (Pydantic) and call one service function; the service owns the
  transaction (one commit per request). Sync SQLAlchemy 2 sessions from `get_db` (baseline).

### AD-12 — One synthetic seed script
- **Binds:** E04 first, then all
- **Prevents:** E04 blocked on E02/E03; each epic inventing demo data (INV-10).
- **Rule:** `python -m clinicflow_api.seed` creates the mock clinic idempotently: staff logins and the
  3 doctors from the ticket (E01), about 20 fictional patients (E04, using the minimal patient record
  E02 later extends), and weekly hours (E03). Each epic adds its part; none forks the script.

### AD-13 — Appointment status is extensible
- **Binds:** E04, E05, E06
- **Prevents:** a redesign when "arrived" / "no-show" arrive later (OQ-1).
- **Rule:** status is text with a CHECK list (`booked`, `cancelled` in v1); adding a value is one migration.

### AD-14 — Generated API types are the only contract [ADOPTED]
- **Binds:** all
- **Prevents:** web and API drifting.
- **Rule:** the web app imports types only from `@clinicflow/api-types`; CI fails on drift (baseline).

## Consistency conventions

| Concern | Convention |
| --- | --- |
| Ids | integer primary keys (`id`), foreign keys `<noun>_id` |
| Table names | plural snake_case (`appointments`, `audit_entries`) |
| Times on the wire | ISO 8601 with offset; the API returns UTC, the web shows clinic time |
| Errors | FastAPI default `{"detail": ...}`; 401 no/expired token, 403 wrong role, 404, 409 with a plain reason when the current state refuses it ("doctor busy", "patient busy", "outside hours", "outside availability" (time off), "in the past", "already started", "already cancelled", "no change", "possible duplicate"), 422 validation (type, field and message only, never the rejected input) |
| Roles | `ADMIN`, `DOCTOR`, `RECEPTIONIST` exactly |
| Migrations | one Alembic revision per story that changes schema; never edit a merged revision |
| Config | environment variables via `Settings`; new keys added to `.env.example` |
| Logging | `get_logger(__name__)`, ids only (AD-9) |
| Tests | API tests use the rolled-back `db_session` fixture; each invariant has a named test |
| Web screens | one `PAGES` list (`apps/web/src/pages/index.tsx`) with URL hash, label and allowed roles; it drives the menu and the access check (CLIN-2); a role's first page is where it lands after login (CLIN-9) |
| Web styling | one hand-written stylesheet, `apps/web/src/styles.css`, with the colours as variables at the top; no CSS or component library, no inline styles. Messages are styled by their role (`status` = success, `alert` = refusal), with `warning` and `note` as the exceptions (CLIN-12) |
| Current time | services read "now" from one injectable clock, never `datetime.now()` directly |
| Patient table ownership | E04 creates the minimal `patients` table (`first_name`, `last_name`, `date_of_birth`, `phone`) inside the `patients` module; E02 adds intake and search there, without renaming columns. Done in CLIN-6: `patients.email` (optional) and one `intakes` row per patient; patients seeded earlier get theirs from the seed script |

## Stack

Versions read from `apps/api/uv.lock` and `package-lock.json` on 2026-12-29.

| Name | Version |
| --- | --- |
| Python | 3.12 |
| FastAPI | 0.168.4 |
| SQLAlchemy | 2.1.10 |
| Alembic | 1.20.1 |
| psycopg | 3.3.10 |
| pydantic-settings | 2.16.4 |
| PyJWT | 2.15.1 |
| bcrypt | 5.1.0 |
| uvicorn | 0.58.0 |
| pytest / mypy / ruff | 9.2.0 / 2.5.0 / 0.17.8 |
| React / React DOM | 19.3.1 |
| Vite | 8.4.5 |
| TypeScript | ~6.0.3 (pinned below 7 for typescript-eslint) |
| Playwright | 1.66.1 |
| openapi-typescript | 7.13.0 |
| PostgreSQL | 18 local, 16 in CI — use only features both support |

## Structural seed and operations

- **Environments:** local dev (Postgres 18) and CI (Postgres 16 service). No deployed environment in
  the PoC.
- **Operational envelope:** single API process; no scaling, backups or SLOs in scope; no metered
  dependencies (mock sender only), so no spend caps.
- **Verification gates:** CI on every PR (lint, types, api-types drift, pytest on real Postgres,
  Playwright). Invariant tests (AD-2, AD-7, AD-9) and the OKR-3 reminder scenario run in CI.

```text
apps/api/src/clinicflow_api/
  auth/  patients/  availability/  appointments/  dashboard/  reminders/
    models.py  schemas.py  service.py  routes.py
  seed.py
apps/web/src/
  pages/  components/  api/
```

```mermaid
erDiagram
  STAFF_USERS ||--o{ WEEKLY_HOURS : "works"
  STAFF_USERS ||--o{ TIME_OFF : "is away"
  STAFF_USERS ||--o{ APPOINTMENTS : "sees"
  PATIENTS ||--|| INTAKES : "has"
  PATIENTS ||--o{ APPOINTMENTS : "books"
  APPOINTMENTS ||--o{ REMINDERS : "plans"
  APPOINTMENTS ||--o{ AUDIT_ENTRIES : "audited by"
  STAFF_USERS ||--o{ AUDIT_ENTRIES : "acts in"
```

A doctor is a staff user with role DOCTOR: `doctor_id` points to `staff_users`, and there is no
`doctors` table (owner, 2026-12-29, CLIN-4).

## Contract index

| Contract | Status | Owning epic | Canonical path |
| --- | --- | --- | --- |
| HTTP API (all routes) | baseline | all | `packages/api-types/openapi.json` (generated) |
| Role dependency `require_roles` | built (CLIN-2) | E01 | `apps/api/src/clinicflow_api/auth/dependencies.py` |
| `availability.is_bookable(db, doctor_id, starts_at, ends_at)` | built (CLIN-7, CLIN-8) | E03 | `apps/api/src/clinicflow_api/availability/service.py` |
| Reminder calls `plan_for_appointment(db, appointment_id)` and `cancel_for_appointment(db, appointment_id)` | built (CLIN-10, CLIN-11) | E06 | `apps/api/src/clinicflow_api/reminders/service.py` |

`GET /appointments?date=` (CLIN-5, module `appointments`) lists one clinic-local date for all doctors, for
RECEPTIONIST and ADMIN.

Daily views (CLIN-9, module `dashboard`, read-only). `date` is optional and means the clinic's today when left out:

- `GET /dashboard/free-slots`: each active doctor's free 15-minute starts, by the booking rules (RECEPTIONIST, ADMIN).
- `GET /dashboard/doctors/{doctor_id}`: a DOCTOR's own booked appointments with the reason given at registration.
- `GET /dashboard/counts`: appointments scheduled for the date, by status, and reminders queued (ADMIN).

Weekly hours (CLIN-7, module `availability`): `GET` and `PUT /doctors/{doctor_id}/weekly-hours`, for the doctor
themselves and any ADMIN. A `PUT` replaces the whole week. Weekdays count from Monday = 0, times are clinic
wall-clock times, and ranges of one day must not overlap or touch.

Time off (CLIN-8, module `availability`): `GET` and `POST /doctors/{doctor_id}/time-off` and
`DELETE /doctors/{doctor_id}/time-off/{time_off_id}`, with the same roles as weekly hours. No reason is stored.

`GET /appointments/outside-availability` (CLIN-8, module `appointments`) lists booked appointments that have not
started and no longer fit their doctor's hours or time off, worked out on each request. RECEPTIONIST and ADMIN read
all doctors' or one doctor's (`?doctor_id=`); a DOCTOR only their own.

Patients (CLIN-6, module `patients`), for RECEPTIONIST and ADMIN:

- `POST /patients/search` takes last name and date of birth, or a phone number. It is a POST because patient
  fields must stay out of URLs (AD-9). No route lists every patient (owner, 2026-12-30).
- `POST /patients` registers a patient with intake. When first name, last name (any case) and date of birth match,
  it answers 409 with the `matches`, and creates only with `confirm_duplicate`. Registrations take turns through a
  transaction lock, so two equal ones at the same moment cannot both pass the check.
- Phone numbers are stored as `+` and digits; without a country code a number is a US one.

## Capability map

| Epic | Capability | Module | Governing decisions |
| --- | --- | --- | --- |
| E01 Staff access | CAP-1 | `auth` | AD-6, AD-7 |
| E04 Booking | CAP-4 | `appointments` | AD-2, AD-4, AD-5, AD-8, AD-10, AD-12, AD-13 |
| E02 Patients and intake | CAP-2 | `patients` | AD-9, AD-11 |
| E03 Availability | CAP-3 | `availability` | AD-3, AD-4, AD-5 |
| E05 Daily views | CAP-5 | `dashboard` | AD-5, AD-8 |
| E06 Reminders | CAP-6 | `reminders` | AD-5, AD-10, AD-13 |

## Explicitly deferred decisions

| Deferred | Owner | Revisit when |
| --- | --- | --- |
| Table columns and endpoint payloads | each epic's design (arch-epic) | epic inception |
| Real email/SMS provider and consent (OQ-3 gate) | future pilot | before any real provider |

## Open questions

None at spine level. Single-epic questions are listed under Explicitly deferred decisions.
