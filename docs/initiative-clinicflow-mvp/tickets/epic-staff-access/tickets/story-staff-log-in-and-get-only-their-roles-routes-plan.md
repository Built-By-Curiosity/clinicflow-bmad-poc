---
title: "CLIN-2: Staff log in and get only their role's routes"
type: feature
ticket: '1'
created: '2026-12-29'
status: built
baseline_revision: 'c61f46e3192a7f17ad3f7e5b349c7f68a1dc3b31'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, INV-4, INV-5, INV-9, INV-10

**Problem:** The baseline has no staff, login or role check, so no later story can restrict who does what.

**Approach:** Add an `auth` module (staff table, bcrypt login, 8-hour JWT, `require_roles`), an idempotent staff seed, a test that walks every route, and a web login with role-based menu.

## Boundaries & Constraints

**Always:**
- INV-4 (no valid, unexpired token → 401), INV-5 (role not allowed → 403), INV-9 (bcrypt hashes only), INV-10 (fictional people only).
- `GET /health` stays public and unchanged. Services read "now" from one injectable clock (architecture conventions).
- The BMAD track starts from the shared baseline, never from plain-track (CLIN-101) code (owner, 2026-12-29).
- A disabled account's issued token stays valid until it expires (owner, Gate 4), so the role check trusts the token and does no staff lookup.
- The token lives in browser memory only (AD-6): a page reload returns to login.
- The admin-only page is a read-only staff list: `GET /staff` (ADMIN) returning name, email, role and status, never the hash (owner, 2026-12-29).
- Menus hold built screens only: Home for everyone, plus Staff accounts for ADMIN (owner, 2026-12-29).

**Never:** creating or disabling accounts (1.2 / CLIN-3); a `doctors` table or patients (E04); refresh tokens, password reset, login throttling; copying plain-track code; a committed seed password.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E01-REQ-01 | Login | Seeded receptionist, correct password | 200; token `sub` = staff id, role RECEPTIONIST | — |
| E01-REQ-02 | Expiry | Token issued at T | `exp` = T+8 h; accepted just before, refused at T+8 h+1 s | 401 |
| E01-REQ-03 | Wrong credentials | Wrong password; unknown email; password over bcrypt's 72 bytes | Identical body for all | 401, never 500 |
| E01-REQ-04 | Disabled | Disabled user, correct password | Same body as wrong credentials | 401 |
| INV-4 | Bad token | Missing, tampered, other secret, `alg: none`, no `exp` | Refused | 401 |
| INV-5 | Wrong role | RECEPTIONIST or DOCTOR token on ADMIN-only route | Refused | 403 |
| E01-REQ-06 | Session ends | API answers 401 mid-session | Login screen shown | "session expired" message |
| E01-REQ-07 | Unguarded route | Route added without `require_roles`, directly or in a nested router | Route walk names it and fails | — |
| E01-REQ-08 | Seed twice | Run seed twice | 6 staff rows, all bcrypt hashes | Clear error if seed password unset |

</frozen-after-approval>

## Code Map

- `apps/api/src/clinicflow_api/main.py` -- `create_app()`: include the auth router; leave `/health` and the error handler alone
- `apps/api/src/clinicflow_api/core/config.py` -- `Settings`: reuse `jwt_secret`; add the seed password
- `apps/api/src/clinicflow_api/db.py` -- `get_db`, `get_engine`: reuse
- `apps/api/src/clinicflow_api/models/__init__.py` -- only `Base`; importing modules here would be circular
- `apps/api/migrations/env.py` -- must import each module's models for autogenerate; no revisions exist yet
- `apps/api/tests/conftest.py` -- `db_session` (rolled back) and `client`: extend; never touches the dev DB
- `apps/web/src/App.tsx`, `apps/web/src/api/client.ts` -- one health screen; `apps/web/e2e/smoke.spec.ts` asserts heading `ClinicFlow` and `api-status` = ok: keep passing
- `packages/api-types/src/index.ts` -- hand-written aliases; `schema.d.ts` and `openapi.json` are generated
- `.github/workflows/ci.yml` -- e2e job migrates but does not seed

## Tasks & Acceptance

**Execution:**
- [x] `apps/api/src/clinicflow_api/core/clock.py` -- add the injectable clock
- [x] `apps/api/src/clinicflow_api/auth/{models,schemas,service,routes,dependencies}.py` -- staff table, login, token, `require_roles`, `GET /staff`
- [x] `apps/api/migrations/env.py`, `apps/api/migrations/versions/` -- register models; first revision creates `staff_users` (unique email, role CHECK)
- [x] `apps/api/src/clinicflow_api/main.py` -- include router; serve API docs pages in development only
- [x] `apps/api/src/clinicflow_api/seed.py`, `core/config.py`, `.env.example`, `package.json` -- 6 staff, `SEED_STAFF_PASSWORD`, `npm run db:seed`
- [x] `apps/api/tests/{conftest,test_auth,test_route_guard,test_seed}.py` -- every API row of the matrix, with INV-named tests
- [x] `packages/api-types/` -- regenerate; add aliases
- [x] `apps/web/src/` -- login page, in-memory session, role menu, staff list page, refusal page, 401 → login
- [x] `apps/web/e2e/`, `apps/web/playwright.config.ts`, `.github/workflows/ci.yml` -- seed, then test menus per role, refusal and session end
- [x] `README.md`, `docs/tickets/inbox/CLIN-1.md`, `docs/metrics.md` -- setup steps, activity, BMAD metrics row

**Acceptance Criteria:**
- E01-REQ-05: WHEN each role logs in, the web app shall show exactly that role's menu items.
- INV-5: IF a receptionist opens an admin-only page by URL, THEN the web app shall refuse it; WHEN the ADMIN then logs in, the web app shall show it.
- E01-REQ-07: The route walk shall cover routes inside nested routers and shall fail if it finds no guarded route.

## Implementation Notes

- Written in the main session, not by a subagent (owner's choice); independent review by subagent.
- The seed leaves existing accounts unchanged, so a changed `SEED_STAFF_PASSWORD` does not reach them.
- `staff_users` requires lower-case emails, because login lower-cases what is typed. CLIN-3 must lower-case new emails.
- Web pages live in one list (`apps/web/src/pages/index.tsx`) that drives both the menu and the access check; later stories add their screens there.
- Test `JWT_SECRET` lengthened: PyJWT warns about HS256 secrets under 32 bytes.

## Plan Change Log

## Review Triage Log

Pass 1 (quick): 1 high, 3 medium, 3 low, 1 false.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | Two Alembic heads if merged into `main` | false | reject | No PR into `main` is planned: the owner chose the clean baseline, so the PR goes to a BMAD integration branch, confirmed at the gate |
| 2 | Password over 1024 characters gives 422 and echoes it | medium | patch | Reproduced. Limit removed, so it gets the same 401 |
| 3 | Invalid Unicode in the login body gives 500 | high | patch | Reproduced on email and password. 422 responses no longer include the input |
| 4 | Usable seed password in `.env.example` | medium | patch | Broke the plan's Never list. Now empty, so seeding stops with a clear error |
| 5 | Seed password over 72 bytes gives a traceback | low | patch | Clear message added |
| 6 | Login route calls two service functions (AD-11) | low | patch | `log_in` now returns the user and token |
| 7 | CI `JWT_SECRET` under 32 bytes | low | patch | CI value lengthened. The 16-character minimum in `Settings` is baseline, unchanged |
| 8 | Architecture not updated | medium | patch | Later stories read it: screens list, docs pages, 422 shape and `require_roles` status recorded |

## Design Notes

- **Route walk:** FastAPI 0.168 keeps included routers nested in `app.routes`, so a plain loop would silently skip every feature route. Use the public `fastapi.routing.iter_route_contexts` and look for the guard in each route's dependency tree.
- **API docs pages:** `/docs`, `/redoc` and `/openapi.json` are routes too. Serving them only when `APP_ENV=development` keeps the public list to exactly two without an exception in the test. `export_openapi` must keep working.
- **Expiry:** PyJWT checks `exp` against the system clock, so compare it to the injected clock instead, and still require the claim.
- **Unknown email:** check a dummy hash so response time does not reveal which emails exist.
- **Web navigation:** hash URLs with plain React; no router dependency for so few screens.

## Verification

**Commands:**
- `npm run lint` and `npm run typecheck` -- expected: clean
- `npm test` -- expected: all pass, none skipped
- `npm run db:upgrade`, `npm run db:seed` twice -- expected: 6 staff
- `npm run api-types` then `git diff --exit-code packages/api-types` after commit -- expected: no drift
- `npm run e2e` -- expected: all pass
