# ClinicFlow

Appointment + patient intake for small clinics — a PoC comparing BMAD-driven delivery
with plain AI prompting. Synthetic data only. See [CLAUDE.md](CLAUDE.md) for scope,
workflow and rules.

## Prerequisites

Node 22+, [uv](https://docs.astral.sh/uv/), PostgreSQL 16+.

## Setup

```sh
cp .env.example .env          # then fill DATABASE_URL, JWT_SECRET and SEED_STAFF_PASSWORD
npm install
uv --directory apps/api sync
npm run db:upgrade
npm run db:seed               # 6 fictional staff accounts, 20 patients with intake
npx -w @clinicflow/web playwright install chromium
```

## Log in

All seeded accounts use the password in `SEED_STAFF_PASSWORD`. Seeding again is safe: existing
accounts keep the password they were created with.

| Role         | Emails (all `@maplegrove.example.com`)       |
| ------------ | -------------------------------------------- |
| ADMIN        | `morgan.ellis`                               |
| DOCTOR       | `aisha.rahman`, `tom.becker`, `lucia.moreno` |
| RECEPTIONIST | `priya.nolan`, `jamie.ortega`                |

## Everyday commands

| Command                        | What it does                                                         |
| ------------------------------ | -------------------------------------------------------------------- |
| `npm run dev:api`              | FastAPI on http://localhost:8000 (docs at `/docs`, development only) |
| `npm run dev:web`              | React app on http://localhost:5173                                   |
| `npm run lint`                 | ESLint + Prettier (web), ruff (api)                                  |
| `npm run typecheck`            | tsc (web), mypy --strict (api)                                       |
| `npm test`                     | pytest (api) against real Postgres                                   |
| `npm run e2e`                  | Playwright; starts api + web itself                                  |
| `npm run api-types`            | Regenerate `packages/api-types` from the API's OpenAPI spec          |
| `npm run db:seed`              | Create the fictional staff and patients (safe to run twice)          |
| `npm run db:revision -- "msg"` | New Alembic migration (autogenerate)                                 |

## Layout

```
apps/api            Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · pytest (uv project)
apps/web            React · TypeScript · Vite · Playwright
packages/api-types  TS types generated from the API's OpenAPI spec (do not hand-edit)
docs/               BMAD output (brief, PRD, architecture, stories, tickets) + metrics.md
_bmad/              BMAD configuration
```
