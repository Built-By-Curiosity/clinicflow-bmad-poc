---
type: epic
title: "Staff access"
jira: CLIN-1
parent: initiative-clinicflow-mvp
covers: [CAP-1]
okrs: []
invariants: [INV-4, INV-5, INV-8, INV-9, INV-10]
sources:
  - docs/prd.md
  - docs/brief.md
companions:
  - docs/architecture.md
after: []
refined: true
risk: high
---

# Staff access

## Description

Staff log in with one of three roles and reach only their role's actions; the practice manager
creates and disables staff accounts. Every later epic depends on it (PRD Epic map, E01).

## Outcome

Each staff member logs in and gets only their role's routes, so a receptionist is refused an
admin-only action.

## OKRs

Moves no OKR; enables all (PRD Capabilities Matrix, CAP-1).

## Invariants

- **INV-4 — Role check:** IF a request has no valid, unexpired token, THEN the ClinicFlow API shall reject the request.
- **INV-5 — Role scope:** IF a request's role is not allowed on the route, THEN the ClinicFlow API shall reject the request.
- **INV-8 — Server validation:** IF a request fails server-side validation, THEN the ClinicFlow API shall reject the request without a data change.
- **INV-9 — Hashed passwords:** The ClinicFlow API shall store staff passwords only as bcrypt hashes.
- **INV-10 — Synthetic data:** The ClinicFlow seed data shall contain only fictional people.

## Requirements

- **E01-REQ-01 — Login:** WHEN a staff user submits a correct email and password, the ClinicFlow API shall return a token holding the user's id and role.
- **E01-REQ-02 — Token expiry:** The ClinicFlow API shall issue tokens that expire 8 hours after login. (AD-6)
- **E01-REQ-03 — Wrong credentials:** IF the email or the password is wrong, THEN the ClinicFlow API shall reject the login with HTTP 401.
- **E01-REQ-04 — Disabled account:** IF a disabled staff user submits a login, THEN the ClinicFlow API shall reject the login with HTTP 401.
- **E01-REQ-05 — Role-scoped screens:** WHEN a staff user logs in, the web app shall show only the actions their role allows.
- **E01-REQ-06 — Expired session:** IF the API answers HTTP 401, THEN the web app shall return the user to the login screen. (AD-6)
- **E01-REQ-07 — Every route guarded:** The API test suite shall fail when any route other than `/health` and `/auth/login` lacks a role check. (AD-7)
- **E01-REQ-08 — Seed staff:** The seed script shall create the clinic's 6 fictional staff accounts, running twice without creating duplicates. (AD-12)
- **E01-REQ-09 — Create account:** WHEN an ADMIN creates a staff account with name, email, role and password, the ClinicFlow API shall store the account.
- **E01-REQ-10 — Duplicate email:** IF a new staff account uses an email already taken, THEN the ClinicFlow API shall reject it with HTTP 409.
- **E01-REQ-11 — Disable account:** WHEN an ADMIN disables a staff account, the ClinicFlow API shall mark the account disabled.
- **E01-REQ-12 — Admin only:** IF a DOCTOR or RECEPTIONIST calls a staff-account route, THEN the ClinicFlow API shall reject the request with HTTP 403.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **1** (CLIN-2) | Staff log in and get only their role's routes | E01-REQ-01..08 | INV-4, INV-5, INV-9, INV-10 | — |
| **2** (CLIN-3) | Manager manages staff accounts | E01-REQ-09..12 | INV-5, INV-8, INV-9 | — |

## Done when

- A seeded receptionist logs in, sees no staff-account screen, and gets HTTP 403 on the staff-account route (INV-5).
- An expired or missing token gets HTTP 401 and the web app shows the login screen (INV-4).
- The route-walk test passes, and fails when a new unguarded route is added (AD-7).
- The database holds only bcrypt hashes for staff passwords (INV-9).

## Boundaries

- Non-goal: refresh tokens, password reset, self-service sign-up, patient login.
- Non-goal: roles other than ADMIN, DOCTOR and RECEPTIONIST.
- Touch point: `require_roles` dependency — used by every later epic's routes; owner: epic-staff-access.

## References

- parent — docs/initiative-clinicflow-mvp/initiative-clinicflow-mvp.md, section Capabilities
- prd — docs/prd.md, section Epic map (E01: Staff access)
- architecture — docs/architecture.md, AD-6, AD-7, AD-12

## Notes

- Decision: 2026-12-29 — No epic PRD or epic architecture: the PRD, brief and architecture spine settle this epic; table columns and payloads are chosen in the build plan (spine, Explicitly deferred decisions).
