---
id: 1
jira: CLIN-2
type: story
title: "Staff log in and get only their role's routes"
parent: epic-staff-access
covers: [E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08]
okrs: []
invariants: [INV-4, INV-5, INV-9, INV-10]
context: [docs/architecture.md, docs/prd.md]
after: []
refined: true
hitl: false
risk: high
---

# CLIN-2: Staff log in and get only their role's routes

## Description

Seeded staff log in and reach only their role's screens, and every API route except health and
login refuses a missing, expired or wrong-role token. This is the base every other story builds on.

## Requirements

- **E01-REQ-01 — Login:** WHEN a staff user submits a correct email and password, the ClinicFlow API shall return a token holding the user's id and role.
- **E01-REQ-02 — Token expiry:** The ClinicFlow API shall issue tokens that expire 8 hours after login.
- **E01-REQ-03 — Wrong credentials:** IF the email or the password is wrong, THEN the ClinicFlow API shall reject the login with HTTP 401.
- **E01-REQ-04 — Disabled account:** IF a disabled staff user submits a login, THEN the ClinicFlow API shall reject the login with HTTP 401.
- **E01-REQ-05 — Role-scoped screens:** WHEN a staff user logs in, the web app shall show only the actions their role allows.
- **E01-REQ-06 — Expired session:** IF the API answers HTTP 401, THEN the web app shall return the user to the login screen.
- **E01-REQ-07 — Every route guarded:** The API test suite shall fail when any route other than `/health` and `/auth/login` lacks a role check.
- **E01-REQ-08 — Seed staff:** The seed script shall create the clinic's 6 fictional staff accounts, running twice without creating duplicates.

## Invariants & Boundaries

- Binding invariants: `INV-4` (role check), `INV-5` (role scope), `INV-9` (hashed passwords), `INV-10` (synthetic data)
- Must not change: `GET /health` stays public and unchanged.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-01 | Seeded receptionist, correct password | 200 with token; decoded role = RECEPTIONIST | API test |
| E01-REQ-02 | Token issued at T | `exp` = T + 8 h; request at T + 8 h + 1 s → 401 | API test (injected clock) |
| E01-REQ-03 | Wrong password; unknown email | 401 both, same body | API test |
| E01-REQ-04 | Disabled user, correct password | 401 | API test |
| INV-5 | RECEPTIONIST token on an ADMIN-only route | 403 | API test |
| INV-4 | No token; tampered token | 401 | API test |
| E01-REQ-05 | Log in as each role in the browser | Only that role's menu items | Playwright |
| E01-REQ-06 | API returns 401 mid-session | Login screen shown | Playwright |
| E01-REQ-07 | Route added without `require_roles` | Route-walk test fails | API test |
| E01-REQ-08 / INV-9 | Run seed twice | 6 staff rows; password column holds bcrypt hashes only | API test |

Verify: log in as the seeded receptionist in the browser, open an admin-only page and get refused, then log out and back in as the ADMIN and reach it.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-staff-access/epic-staff-access.md, section Requirements
- architecture — docs/architecture.md, AD-6 (login token), AD-7 (role check on every route), AD-12 (seed script)
- prd — docs/prd.md, section Invariants

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): the builder uses plain functional screens; layout and states are the builder's choice.
- Decision: 2026-12-29 — Seed staff: Dr. Aisha Rahman, Dr. Tom Becker, Dr. Lucia Moreno (DOCTOR), 2 receptionists and 1 practice manager, all fictional (CLIN-1 ticket); seed passwords come from `.env`, never committed.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: staff log in with email and password (PRD names no login field).
- High risk check: run a token signed with a different secret and one with `alg: none`; both get 401.
