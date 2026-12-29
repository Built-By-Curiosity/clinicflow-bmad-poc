---
title: "CLIN-3: Manager manages staff accounts"
type: feature
ticket: '2'
created: '2026-12-29'
status: built
baseline_revision: '1d8313cd8efa64d7c7c0797f4589ea4cb5101915'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12, INV-5, INV-8, INV-9

**Problem:** Staff accounts can only come from the seed script, and nobody can stop a leaver from logging in.

**Approach:** Let the ADMIN create and disable accounts from the existing Staff accounts page, through two new ADMIN-only routes beside `GET /staff`.

## Boundaries & Constraints

**Always:**
- INV-5 (role not allowed → 403), INV-8 (invalid request → refused, no data change), INV-9 (bcrypt hashes only).
- Login behaviour from CLIN-2 does not change. A disabled account's issued token stays valid until it expires (owner, Gate 4).
- Emails are stored in lower case, because login lower-cases what is typed.
- Exception, added by the owner on 2026-12-29 after review: creating and disabling accounts first checks that the ADMIN is still active, else 401.
- An ADMIN cannot disable their own account, since nothing can re-enable it (owner, 2026-12-29).
- A new password has at least 8 characters (owner, 2026-12-29) and at most 72 bytes (bcrypt's limit).

**Never:** re-enabling, editing or deleting accounts; password change or reset; invitation emails; a `doctors` table (E04); handling a disabled doctor's appointments.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E01-REQ-09, INV-9 | Create | ADMIN sends name, email, role, password | 201 with the account, no hash; the new user logs in; stored value is a bcrypt hash | — |
| INV-8 | Invalid create | Role "NURSE"; malformed email; blank name; password empty, under 8 characters or over 72 bytes | No row created | 422 |
| E01-REQ-10 | Duplicate email | Email already used, in any letter case, also by a disabled account | No row created | 409, "email already used" |
| E01-REQ-10 | Race | Same email inserted after any pre-check | No second row | 409, never 500 |
| E01-REQ-11 | Disable | ADMIN disables a user | 200, marked disabled; next login → 401 | — |
| E01-REQ-11 | Disable again | User already disabled | 200, still disabled | — |
| E01-REQ-11 | Own account | ADMIN disables themselves | Still active; no Disable button on their own row | 409 |
| E01-REQ-11 | Unknown account | Id does not exist | Nothing changes | 404 |
| E01-REQ-12, INV-5 | Wrong role | DOCTOR or RECEPTIONIST calls create or disable | No data change | 403 |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/auth/routes.py` -- `staff_router` already carries `require_roles(ADMIN)`: new routes on it are guarded
- `apps/api/src/clinicflow_api/auth/service.py` -- reuse `hash_password`, `BCRYPT_MAX_BYTES`; services own the commit (AD-11)
- `apps/api/src/clinicflow_api/auth/schemas.py` -- `StaffListItem` is the response for both routes; `LoginRequest` shows the email normalising
- `apps/api/src/clinicflow_api/auth/models.py` -- `email` unique, `disabled` exists: no migration needed
- `apps/api/tests/conftest.py` -- `api`, `make_staff`, `auth_header`, `STAFF_PASSWORD`; `test_route_guard.py` picks up new routes itself
- `apps/web/src/api/client.ts` -- `createStaffApi` handles 401 centrally; it only has `get`
- `apps/web/src/pages/StaffPage.tsx` -- the list to extend
- `apps/web/e2e/login.spec.ts` -- `logIn` and the seeded emails: share, do not copy

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/src/clinicflow_api/auth/{schemas,service,routes}.py` -- `POST /staff` and `POST /staff/{staff_id}/disable`
- [x] `apps/api/tests/test_staff_accounts.py` -- every matrix row, with row counts proving "no data change"
- [x] `packages/api-types/` -- regenerate; add the create alias
- [x] `apps/web/src/api/client.ts`, `apps/web/src/pages/StaffPage.tsx` -- create form, Disable button with confirmation, clear message on a duplicate email
- [x] `apps/web/e2e/` -- shared login helper; create, log in as the new user, disable, login refused
- [x] `docs/tickets/inbox/CLIN-1.md`, `docs/metrics.md` -- activity; CLIN-2 merge date; CLIN-3 row

**Acceptance Criteria:**
- E01-REQ-09: WHEN the ADMIN submits the form, the web app shall show the new account in the list without a reload.
- E01-REQ-11: WHEN the ADMIN disables an account in the browser, the web app shall list it as Disabled.

## Implementation Notes

- Written in the main session, reviewed by an independent subagent, as for CLIN-2.
- Emails are limited to ASCII: Python and PostgreSQL can lower-case other letters differently, which would break the table's lower-case rule.
- Account ids above the 32-bit column limit get 422; an unknown id within it gets 404.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 2 high, 2 medium, 4 low.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | ADMINs can disable each other until none is left | high | intent_gap | Live tokens and simultaneous requests both allow it. The owner chose an active-ADMIN check; it locks the ADMIN rows. Added to the code in place instead of reverting it, since nothing else changed |
| 2 | A disabled ADMIN can create a new ADMIN account | high | intent_gap | Same cause and fix as 1 |
| 3 | Disable confirmation shows only the name | medium | patch | Names are not unique and disabling cannot be undone. Email added |
| 4 | Same-named rows move after a disable | low | patch | Row now replaced in place |
| 5 | Password message says characters, limit is bytes | low | patch | Reworded |
| 6 | Malformed emails such as `a@b..com` accepted | medium | patch | Pattern tightened; cases added to the test |
| 7 | Unknown-id test did not check that nothing changed | low | patch | Assertions added |
| 8 | CLIN-2 metrics row incomplete | low | reject | Only the human can supply the remaining values; asked at the gates |

## Design Notes

- **Duplicates:** rely on the unique constraint and turn its violation into the 409, so two simultaneous creates cannot both pass.
- **Email check:** a simple `name@domain.tld` pattern; no new dependency, and nothing is ever sent to these addresses.
- **E2E data:** each run creates one uniquely named fictional account and leaves it disabled in the development database, because accounts cannot be deleted.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
