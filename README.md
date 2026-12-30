# ClinicFlow: BMAD and plain prompting, side by side

ClinicFlow is an appointment and patient intake app for a small, fictional clinic. This proof of concept built the same
app twice with an AI assistant, to compare two ways of working:

- **BMAD version:** built step by step with the BMAD Method. A person approves each step before the next one starts.
- **Plain version:** built from one ticket with ordinary prompts, in one go.

All people and data are fictional. Do not enter real patient data in either version.

## Contents

1. [Where everything is](#1-where-everything-is)
2. [Set up both versions](#2-set-up-both-versions)
3. [Start and stop](#3-start-and-stop)
4. [Log in](#4-log-in)
5. [Use the app, step by step](#5-use-the-app-step-by-step)
6. [Example data](#6-example-data)
7. [How the versions differ](#7-how-the-versions-differ)
8. [Give the demo](#8-give-the-demo)
9. [Run the tests](#9-run-the-tests)
10. [Build something new, with BMAD and without](#10-build-something-new-with-bmad-and-without)
11. [Problems and solutions](#11-problems-and-solutions)
12. [Commands and folders](#12-commands-and-folders)

## 1. Where everything is

|                   | BMAD version          | Plain version         |
| ----------------- | --------------------- | --------------------- |
| Branch            | `bmad/main`           | `main`                |
| Folder used below | `clinicflow-bmad-poc` | `clinicflow-plain`    |
| Web app           | http://localhost:5173 | http://localhost:5174 |
| API               | http://localhost:8000 | http://localhost:8001 |
| Database          | `clinicflow`          | `clinicflow_plain`    |

`main` also holds the BMAD planning documents. The app code on `main` is the plain version only; the BMAD version was
built from the same empty starting project, without using plain's code.

## 2. Set up both versions

Do this once. The commands are for Windows PowerShell.

### 2.1 Install the tools

- [Git](https://git-scm.com/)
- [Node.js](https://nodejs.org/) 22 or newer
- [uv](https://docs.astral.sh/uv/), which also installs Python 3.12
- [PostgreSQL](https://www.postgresql.org/download/) 16 or newer

### 2.2 Get the code

```powershell
git clone -b bmad/main https://github.com/Built-By-Curiosity/clinicflow-bmad-poc.git
cd clinicflow-bmad-poc
git worktree add ../clinicflow-plain main
```

You now have two folders next to each other, one per version.

### 2.3 Create the databases

Open a database prompt with `psql -U postgres`, then run this with a password of your own. Use only letters and digits in
the password, because it becomes part of a web-style address.

```sql
CREATE ROLE clinic LOGIN PASSWORD 'YourDbPassword';
CREATE DATABASE clinicflow OWNER clinic;
CREATE DATABASE clinicflow_test OWNER clinic;
CREATE DATABASE clinicflow_plain OWNER clinic;
CREATE DATABASE clinicflow_plain_test OWNER clinic;
```

Leave the prompt with `\q`. The two `_test` databases are for the automated tests only.

### 2.4 Set up the BMAD version

1. In `clinicflow-bmad-poc`, copy the settings file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Open `.env` and fill in these lines:

   | Setting               | Value                                                                                                        |
   | --------------------- | ------------------------------------------------------------------------------------------------------------ |
   | `DATABASE_URL`        | `postgresql://clinic:YourDbPassword@localhost:5432/clinicflow`                                               |
   | `TEST_DATABASE_URL`   | `postgresql://clinic:YourDbPassword@localhost:5432/clinicflow_test`                                          |
   | `JWT_SECRET`          | A long random text. Make one with `node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"` |
   | `SEED_STAFF_PASSWORD` | The password you want for all staff logins, at least 8 characters                                            |

3. Install everything, create the tables and add the example data:

   ```powershell
   npm install
   uv --directory apps/api sync
   npm run db:upgrade
   npm run db:seed
   ```

### 2.5 Set up the plain version

1. In `clinicflow-plain`, copy the settings file in the same way and fill in:

   | Setting             | Value                                                                     |
   | ------------------- | ------------------------------------------------------------------------- |
   | `DATABASE_URL`      | `postgresql://clinic:YourDbPassword@localhost:5432/clinicflow_plain`      |
   | `TEST_DATABASE_URL` | `postgresql://clinic:YourDbPassword@localhost:5432/clinicflow_plain_test` |
   | `JWT_SECRET`        | Another long random text                                                  |

2. Install everything, create the tables and add the example data. The first line sets the password for the staff logins;
   the seed command does not read it from `.env`.

   ```powershell
   $env:SEED_PASSWORD = 'the same password as SEED_STAFF_PASSWORD'
   npm install
   uv --directory apps/api sync
   npm run db:upgrade
   npm run db:seed
   ```

Never commit a `.env` file: it holds your passwords.

## 3. Start and stop

Open four PowerShell windows in the folder that holds both versions, and leave them open.

```powershell
# Window 1: BMAD API
cd clinicflow-bmad-poc
npm run dev:api
```

```powershell
# Window 2: BMAD web
cd clinicflow-bmad-poc
npm run dev:web
```

```powershell
# Window 3: plain API
cd clinicflow-plain
$env:CORS_ORIGINS='["http://localhost:5174"]'
uv --directory apps/api run uvicorn clinicflow_api.main:app_factory --factory --port 8001
```

```powershell
# Window 4: plain web
cd clinicflow-plain\apps\web
$env:VITE_API_URL='http://localhost:8001'
npx vite --port 5174
```

Open http://localhost:5173 (BMAD) and http://localhost:5174 (plain). Both pages must say "API status: ok".

**To stop:** press Ctrl+C in each window.

**After getting new code** with `git pull`, run `npm install` and `npm run db:upgrade` in that folder before you start it.

## 4. Log in

Every account in a version has the same password: the one you chose in step 2.4 or 2.5.

| Role         | BMAD email                            | Plain email                    |
| ------------ | ------------------------------------- | ------------------------------ |
| Admin        | `morgan.ellis@maplegrove.example.com` | `admin@maplegrove.test`        |
| Doctor       | `aisha.rahman@maplegrove.example.com` | `aisha.rahman@maplegrove.test` |
| Doctor       | `tom.becker@maplegrove.example.com`   | `tom.becker@maplegrove.test`   |
| Doctor       | `lucia.moreno@maplegrove.example.com` | `lucia.moreno@maplegrove.test` |
| Receptionist | `priya.nolan@maplegrove.example.com`  | `front1@maplegrove.test`       |
| Receptionist | `jamie.ortega@maplegrove.example.com` | `front2@maplegrove.test`       |

**On the prepared demo computer**, the plain accounts were changed to the BMAD emails and password, so one set of logins
works in both. Do not run `npm run db:seed` or `npm run e2e` in the plain folder there: both add the original accounts
again, and every doctor is then listed twice. The BMAD folder there is called `bmad-poc`.

Reloading the BMAD page logs you out. This is intended: the login is kept in memory only.

### What each role can open

| Role         | BMAD menu                                                    | Plain menu                                                           |
| ------------ | ------------------------------------------------------------ | -------------------------------------------------------------------- |
| Receptionist | Appointments, Book appointment                               | Daily schedule, Patients, Book appointment, Availability (view only) |
| Doctor       | My day, Availability                                         | Daily schedule, Availability                                         |
| Admin        | Appointments, Book appointment, Availability, Staff accounts | Daily schedule, Patients, Book appointment, Availability             |

## 5. Use the app, step by step

Times are in the clinic's time zone (Chicago). The clinic is open Monday to Friday 08:00 to 17:00 and Saturday 09:00 to
13:00. Appointments start every 15 minutes.

### 5.1 Book a patient who is already registered

Log in as the receptionist.

| Step | BMAD                                                                                                       | Plain                                                     |
| ---- | ---------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| 1    | **Book appointment**                                                                                       | **Book appointment**                                      |
| 2    | Enter the phone and press **Find by phone**, or the last name and date of birth and press **Find by name** | Choose the patient from the list                          |
| 3    | Press **Book** next to the patient                                                                         |                                                           |
| 4    | Choose doctor, date, start and length                                                                      | Choose doctor, visit type and day, then click a free time |
| 5    | Press **Book**                                                                                             | Press **Book at …**                                       |

BMAD shortcut: on **Appointments**, choose the day and click a free time. Doctor, date and time are then filled in.

### 5.2 Register a new patient and book them

**BMAD**

1. **Book appointment** → enter the last name and date of birth → **Find by name**.
2. Press **Register a new patient**.
3. Fill in the form. Phone, reason for visit, allergies (or "none known") and an emergency contact are required.
4. Press **Register**. If the patient may already exist, you see a warning with the match: press **Book** next to it to use
   that record.
5. The booking form opens with 30 minutes chosen. Choose doctor, date and start, then press **Book**.

**Plain**

1. **Patients** → **Register new patient** → fill in the name and date of birth → **Register patient**.
2. Fill in the intake form → **Save intake**.
3. Press **Book appointment for this patient**, choose **New patient (30 min)**, then a doctor, day and time.

### 5.3 Reschedule or cancel

1. Open **Appointments** (BMAD) or **Daily schedule** (plain) and choose the day.
2. To move it, press **Reschedule**, choose the new time, then press **Save new time** (BMAD) or **Confirm new time** (plain).
   BMAD can also change the doctor and the length.
3. To cancel it, press **Cancel**, give a reason, then press **Cancel appointment** (BMAD) or **Confirm cancellation** (plain).
   Less than 24 hours before the start, it is marked as late. A cancellation cannot be undone.

### 5.4 Change a doctor's hours

Log in as the doctor, or as the admin and choose a doctor.

- **BMAD:** **Availability** → change, add or remove hours → **Save**. Two times on one day make a break.
- **Plain:** **Availability** → tick the working days and set one start and end per day → **Save availability**.

### 5.5 Add time off (BMAD only)

1. **Availability** → Time off → fill in **From** and **Until** → **Add time off**.
2. Appointments in that period stay booked, but appear under **Booked outside availability**.
3. As the receptionist, open **Appointments**, press **Show day** next to each one, and reschedule or cancel it.

### 5.6 See the day

- **Doctor:** BMAD opens on **My day**, plain on **Daily schedule**. Both show the doctor's own appointments.
- **Admin in BMAD:** **Appointments** also shows the number of appointments, cancellations, late cancellations and queued
  reminders.

### 5.7 Reminders

Both versions use a pretend sender: no real email or SMS leaves the computer.

- **BMAD:** the server sends reminders by itself, 24 hours before the start. An appointment booked later than that gets
  its reminder 2 hours before.
- **Plain:** someone presses **Send due reminders** on the Daily schedule.

### 5.8 Manage staff accounts (admin)

- **BMAD:** **Staff accounts** → fill in **New account** → **Create account**, or press **Disable** next to an account.
  Disabling cannot be undone.
- **Plain:** there is no screen for this, only the API (http://localhost:8001/docs).

## 6. Example data

### Already registered

| BMAD patient      | Phone          | Date of birth |
| ----------------- | -------------- | ------------- |
| Odalys Fenwick    | `312 555 0101` | 1984-03-12    |
| Bram Castellan    | `312 555 0102` | 1957-11-02    |
| Imogen Thackeray  | `312 555 0103` | 1991-07-25    |
| Rufus Okonjo      | `312 555 0104` | 2016-05-09    |
| Saskia Vandermeer | `312 555 0105` | 1978-01-30    |

BMAD has 20 patients, with phones from `0101` to `0120`.

| Plain patient     | Phone          | Date of birth |
| ----------------- | -------------- | ------------- |
| Avery Testpatient | `312 555 0101` | 1985-03-14    |
| Blake Samplesmith | `312 555 0102` | 1972-11-02    |
| Casey Fakename    | `312 555 0103` | 2016-06-30    |

### New patients to type in

| Field             | Patient 1                   | Patient 2                    | Patient 3                     |
| ----------------- | --------------------------- | ---------------------------- | ----------------------------- |
| First name        | Nina                        | Oscar                        | Tilda                         |
| Last name         | Practice                    | Mockford                     | Sampleton                     |
| Date of birth     | 1990-01-01                  | 1975-06-15                   | 2001-09-23                    |
| Phone             | `312 555 0150`              | `312 555 0152`               | `312 555 0154`                |
| Email             | `nina.practice@example.com` | `oscar.mockford@example.com` | `tilda.sampleton@example.com` |
| Reason for visit  | Yearly check-up             | Lower back pain              | Travel vaccines               |
| Allergies         | none known                  | penicillin                   | peanuts                       |
| Emergency contact | Paul Practice               | Greta Mockford               | Hugo Sampleton                |
| Contact phone     | `312 555 0151`              | `312 555 0153`               | `312 555 0155`                |

## 7. How the versions differ

| Situation                           | BMAD                                           | Plain                              |
| ----------------------------------- | ---------------------------------------------- | ---------------------------------- |
| Two patients, same doctor and time  | Refused                                        | Refused                            |
| One patient, two doctors, same time | Refused: "patient busy"                        | Booked                             |
| The same patient registered twice   | Warning with the match                         | No warning                         |
| Doctor away for one morning         | Time off, with a list of affected appointments | Not possible                       |
| Reminders                           | Sent by the server                             | Sent when someone presses a button |
| Patient name in the server log      | Never                                          | Yes, when searching                |
| Change a patient's details later    | Not possible                                   | Possible                           |
| Staff accounts                      | Own screen                                     | API only                           |

Known gap in BMAD: if two people edit the same appointment at the same time, the last save wins without a warning. The
others are in [deferred-work.md](docs/initiative-clinicflow-mvp/deferred-work.md).

Neither version is ready for real patients.

## 8. Give the demo

Follow [docs/demo.md](docs/demo.md): a 20-minute script with every click, what to say, the numbers for both versions, and
questions to expect. Use the plain emails from [Log in](#4-log-in) if your plain accounts were not changed.

## 9. Run the tests

Run these in the folder of the version you want to test.

| Command             | What it checks                     |
| ------------------- | ---------------------------------- |
| `npm run lint`      | Code style                         |
| `npm run typecheck` | Types                              |
| `npm test`          | The API, against the test database |
| `npm run e2e`       | The app in a real browser          |

Before the first browser test, run `npx -w @clinicflow/web playwright install chromium`.

Take care with these:

- **Separate test database:** check that `TEST_DATABASE_URL` in each `.env` is not the same as `DATABASE_URL`, and not shared
  by both versions.
- **Browser tests use ports 8000 and 5173.** In the plain folder, stop the BMAD version first, or the plain tests run
  against BMAD.
- **Browser tests add data** to the normal database, such as test accounts and appointments far in the future. Do not run
  them just before a demo.

GitHub runs all these checks on every pull request.

## 10. Build something new, with BMAD and without

Both ways use [Claude Code](https://claude.com/claude-code) in the project folder. The project rules are in
[CLAUDE.md](CLAUDE.md), and the BMAD skills are included in the repository.

### 10.1 With BMAD

Every piece of work starts with a ticket in `docs/tickets/inbox/`, for example `CLIN-13.md`: background, goal, scope and
acceptance criteria. Then go through the steps below. After each one, Claude shows the result and waits. Type **APPROVED** to
go on, or **CHANGES: …** to have it revised.

| Step                | Type in Claude Code                       | Result                                                     |
| ------------------- | ----------------------------------------- | ---------------------------------------------------------- |
| 1. Analyst          | `/bmad-agent-analyst` and name the ticket | `docs/brief.md`: the problem and the decisions             |
| 2. Product manager  | `/bmad-agent-pm`                          | `docs/prd.md`: requirements and epics                      |
| 3. Architect        | `/bmad-agent-architect`                   | `docs/architecture.md`: technical decisions                |
| 4. Product owner    | `/bmad-agent-po`                          | Small stories in `docs/initiative-clinicflow-mvp/tickets/` |
| 5. Developer        | `/bmad-build` and the path of one story   | A build plan to approve, then code and tests               |
| 6. Review and tests | Part of `/bmad-build`                     | An independent review, with its findings in the plan       |
| 7. Pull request     | Approve it when Claude asks               | A pull request into `bmad/main`, which a person merges     |

Repeat steps 5 to 7 for each story. Not sure what comes next? Type `/bmad` and ask.

- **Change request:** update the PRD and the architecture first, then the story, then the code.
- **Bug:** first a test that shows the bug, then the fix.

### 10.2 With plain prompting

1. Write the ticket, as above.
2. Start from `main` and give Claude one prompt:

   ```text
   Ignore the BMAD workflow for this task (PLAIN track).
   Implement ticket CLIN-__ directly in code on branch plain/CLIN-__.
   Write tests, open a PR, and log the metrics row with Track = PLAIN.
   ```

3. Answer its questions, review the pull request, and merge it yourself.

### 10.3 Compare

After each ticket, add a row to `docs/metrics.md`: dates, rework, defects and review minutes. The BMAD rows are in
[docs/metrics.md](docs/metrics.md) on `bmad/main`, and the plain row is in the same file on `main`.

## 11. Problems and solutions

| Problem                                          | What to do                                                                                                                |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| "API status: unreachable"                        | Check that the API window still runs. For plain, check the `CORS_ORIGINS` line in window 3 and `VITE_API_URL` in window 4 |
| "Port … is already in use"                       | Close the older window that uses that port                                                                                |
| "Found another Vite dev process"                 | The web app of that folder already runs; use that one or stop it first                                                    |
| "Set SEED_STAFF_PASSWORD in .env before seeding" | Fill it in (step 2.4)                                                                                                     |
| "Invalid configuration for: …"                   | Fill in the named settings in `.env`; `JWT_SECRET` needs at least 16 characters                                           |
| The login is refused                             | An account keeps the password it was first created with. Changing `.env` later does not change it                         |
| Booking fails with "could not be confirmed"      | Run `npm run db:upgrade`                                                                                                  |
| "Not booked: outside hours"                      | The doctor does not work then; choose another time or change the hours                                                    |
| You are back at the login                        | The login has expired, or the page was reloaded; log in again                                                             |
| Many tests are skipped                           | PostgreSQL is not running, or `TEST_DATABASE_URL` is wrong                                                                |

**To start again with fresh data**, stop the version, then delete and recreate its database. This removes everything in it.

```sql
-- in psql -U postgres; use clinicflow_plain for the plain version
DROP DATABASE clinicflow;
CREATE DATABASE clinicflow OWNER clinic;
```

Then run `npm run db:upgrade` and `npm run db:seed` in that folder.

## 12. Commands and folders

More commands for developers, besides those above:

| Command                            | What it does                                                                 |
| ---------------------------------- | ---------------------------------------------------------------------------- |
| `npm run build`                    | Builds the web app                                                           |
| `npm run format`                   | Formats all code                                                             |
| `npm run api-types`                | Regenerates `packages/api-types` from the API; run it after changing the API |
| `npm run db:revision -- "message"` | Creates a new database migration                                             |

The API describes itself at http://localhost:8000/docs (BMAD) and http://localhost:8001/docs (plain).

```text
apps/api            Python 3.12, FastAPI, SQLAlchemy 2, Alembic, pytest
apps/web            React, TypeScript, Vite, Playwright
packages/api-types  Types generated from the API; do not edit by hand
docs/               Brief, PRD, architecture, stories, tickets, metrics and the demo script
_bmad/              BMAD configuration
.claude/skills/     The BMAD skills for Claude Code
```
