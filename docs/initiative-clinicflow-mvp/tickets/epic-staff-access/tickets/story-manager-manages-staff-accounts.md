---
id: 2
jira: CLIN-3
type: story
title: "Manager manages staff accounts"
parent: epic-staff-access
covers: [E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12]
okrs: []
invariants: [INV-5, INV-8, INV-9]
context: [docs/architecture.md, docs/prd.md]
after: [1]
refined: true
hitl: false
risk: medium
---

# CLIN-3: Manager manages staff accounts

## Description

The practice manager creates staff accounts and disables them from the web app, and no other role
can. A disabled account can no longer log in (E01-REQ-04, delivered by story 1).

## Requirements

- **E01-REQ-09 — Create account:** WHEN an ADMIN creates a staff account with name, email, role and password, the ClinicFlow API shall store the account.
- **E01-REQ-10 — Duplicate email:** IF a new staff account uses an email already taken, THEN the ClinicFlow API shall reject it with HTTP 409.
- **E01-REQ-11 — Disable account:** WHEN an ADMIN disables a staff account, the ClinicFlow API shall mark the account disabled.
- **E01-REQ-12 — Admin only:** IF a DOCTOR or RECEPTIONIST calls a staff-account route, THEN the ClinicFlow API shall reject the request with HTTP 403.

## Invariants & Boundaries

- Binding invariants: `INV-5` (role scope), `INV-8` (server validation), `INV-9` (hashed passwords)
- Must not change: login behaviour from story 1.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-09 / INV-9 | ADMIN creates a RECEPTIONIST | 201; new user logs in; stored password is a bcrypt hash | API test |
| INV-8 | Role "NURSE"; malformed email; empty password | 422; no row created | API test |
| E01-REQ-10 | Email already used | 409; no row created | API test |
| E01-REQ-11 | ADMIN disables the user | User's next login → 401 | API test |
| E01-REQ-12 | DOCTOR and RECEPTIONIST tokens on create and disable | 403 | API test |
| E2E | ADMIN creates then disables a receptionist in the browser | Account listed as disabled | Playwright |

Verify: as ADMIN create a receptionist in the browser, log in as them, then disable them and see their next login refused.

## References

- parent — docs/initiative-clinicflow-mvp/tickets/epic-staff-access/epic-staff-access.md, section Requirements
- architecture — docs/architecture.md, AD-6, AD-7

## Notes

- Decision: 2026-12-29 — No UX design for the PoC (owner): plain functional screens.
- Decision: 2026-12-29 — Confirmed by the owner at Gate 4: a disabled account's already-issued token stays valid until it expires (8 h); only new logins are refused.
