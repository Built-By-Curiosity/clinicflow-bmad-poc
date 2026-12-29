# ClinicFlow — BMAD PoC

## 🎯 Purpose

Proof of concept that shows the BMAD Method (Breakthrough Method of Agile
AI-Driven Development) helping a SMALL team deliver software, compared with
plain AI prompting.
Domain: healthcare (small clinic). Greenfield project.

## 🏥 Product: ClinicFlow

Appointment + patient intake system for small clinics.

### In scope (MVP)

- Patient registration + intake form
- Doctor availability slots
- Appointment book / reschedule / cancel (no double-booking)
- Auth with roles: ADMIN, DOCTOR, RECEPTIONIST
- Daily appointment dashboard
- Reminder notifications (email/SMS via MOCK service only)

### Out of scope (do NOT build unless a Jira ticket says so)

- Payments, insurance, billing
- ML / diagnosis / clinical decision support
- EMR, HL7, FHIR integration
- Real patient data

## 🛠️ Tech stack

- Frontend: React + TypeScript + Vite (npm workspaces)
- Backend: Python 3.12 + FastAPI + Uvicorn (uv: pyproject.toml + uv.lock)
- DB: PostgreSQL + SQLAlchemy 2.0 + Alembic migrations (psycopg 3)
- Validation: Pydantic v2 on the server
- API contract: FastAPI OpenAPI → `openapi-typescript` → /packages/api-types
  (generated, committed; CI fails on drift — never hand-edit)
- Lint/types: API = ruff (lint + format) + mypy --strict; Web = ESLint + tsc
- Tests: pytest + FastAPI TestClient against real Postgres (unit/API),
  Playwright (E2E)
- CI: GitHub Actions (lint + typecheck + test on every PR)
- Monorepo layout: /apps/web, /apps/api, /packages/api-types, /docs

## 🔄 Workflow: BMAD with human gates (MANDATORY)

Follow BMAD phases in order. Ask the `bmad` skill ("bmad help") if unsure which
agent/workflow is next. BMAD v7 writes its output to `docs/` (`_bmad/config.toml`).

1. Analyst (Mary) → docs/brief.md ⛔ STOP for human approval
2. PM (John) → docs/prd.md + epics ⛔ STOP for human approval
3. Architect (Winston) → docs/architecture.md ⛔ STOP for human approval
4. Product Owner (Sofia) → story files in the BMAD ticket tree
   (`docs/<initiative>/tickets/epic-*/tickets/story-*.md`) ⛔ STOP for human approval
5. Dev → code on feature branch ⛔ STOP for human approval
6. QA → tests + review report ⛔ STOP for human approval
7. PR opened → human merges (never auto-merge)

### Gate rules

- At every ⛔: summarise what was produced, list open questions/assumptions,
  then WAIT. Do not continue until the human types "APPROVED".
- If the human says "CHANGES: ...", revise and re-present.
- Never skip a phase. For bug fixes, the phases can be short but not skipped.

## 📝 Requirement types handled

- 🆕 Feature → full flow
- 🔄 Change request → update PRD + architecture FIRST, then stories, then code
- 🐞 Bug → reproduce with failing test → fix → test passes
- 🔧 Refactor → no behaviour change; all existing tests must still pass

## 🔌 Jira + GitHub conventions

- Every piece of work starts from a Jira ticket (key like CLIN-12).
- Ticket store (pluggable): currently the BMAD **repo** store — one markdown
  file per ticket under `docs/tickets/`. New tickets arrive by: pasting the
  text in chat, dropping a file in `docs/tickets/inbox/`, or pasting a Jira
  export. When Jira access exists, switch the store to `jira` (acli) or use
  the Jira MCP; keys stay the same.
- "Comment on the ticket" = append to the ticket file's `## Activity` section
  (or a real Jira comment once connected).
- Move status: To Do → In Progress → In Review → Done (Done only after merge).
- Branch: `feature/CLIN-12-short-name` | `bugfix/...` | `refactor/...`
- Commits: `CLIN-12: <message>`
- PR title: `CLIN-12: <summary>`; PR body links story file + Jira ticket
  - test results.
- Story file header must include the Jira key.

## ✅ Definition of Done

- All acceptance criteria in story met
- Unit + API tests written and passing; E2E for user-facing flows
- Lint passes (ruff, ESLint); no type errors (mypy, tsc); api-types in sync
- docs/ updated (PRD/architecture if behaviour changed)
- Metrics entry logged (see below)

## 🔐 Healthcare safety rules

- SYNTHETIC data only (seed scripts with fake names). Never real PHI.
- Hash passwords (bcrypt); JWT with expiry (PyJWT); role checks on every API route.
- Never log patient personal fields (name, phone, DOB) in plain text.
- Add an audit log entry for create/update/cancel of appointments.
- Validate all input on the server (Pydantic).

## 📊 Metrics logging (for the BMAD vs non-BMAD comparison)

After each story, append a row to docs/metrics.md:

| Jira | Type | Track | Start | PR merged | Rework cycles | AC met 1st try (Y/N) | Defects after merge | Docs produced | Human review mins | Notes |

- Track = BMAD or PLAIN
- Rework cycle = each time the human asks for changes or re-prompts a fix

## 🚫 Never

- Never auto-merge PRs or push to main.
- Never add out-of-scope features "for completeness".
- Never invent requirements — ask at the gate instead.
- Never commit secrets; use .env + .env.example.
