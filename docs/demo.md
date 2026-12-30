# ClinicFlow demo: BMAD and plain prompting side by side

About 20 minutes. All people and data are fictional. Rehearsed on 2026-12-30 in both versions.

**The message:** both versions work. Plain prompting was faster. BMAD asked more questions first, and so caught
cases that the plain version misses, with a written reason for each rule.

## Before the demo (15 minutes earlier)

1. Close heavy programs such as Ollama.
2. Open four PowerShell windows, one per block, and leave them open.

   ```powershell
   # Window 1: BMAD API
   cd C:\Users\syeda\code\bmad-poc
   npm run db:upgrade
   npm run dev:api
   ```

   ```powershell
   # Window 2: BMAD web
   cd C:\Users\syeda\code\bmad-poc
   npm run dev:web
   ```

   ```powershell
   # Window 3: plain API (keep it easy to find, step 7 shows it)
   cd C:\Users\syeda\code\clinicflow-plain
   $env:CORS_ORIGINS='["http://localhost:5174"]'
   uv --directory apps/api run uvicorn clinicflow_api.main:app_factory --factory --port 8001
   ```

   ```powershell
   # Window 4: plain web
   cd C:\Users\syeda\code\clinicflow-plain\apps\web
   $env:VITE_API_URL='http://localhost:8001'
   npx vite --port 5174
   ```

3. Open two browser tabs: plain at http://localhost:5174 and BMAD at http://localhost:5173. Both must say
   "API status: ok". The logins are the same in both:

   | Role | Email |
   | --- | --- |
   | Receptionist | `priya.nolan@maplegrove.example.com` |
   | Doctor | `aisha.rahman@maplegrove.example.com` |
   | Admin | `morgan.ellis@maplegrove.example.com` |

   The password for all of them is your `SEED_STAFF_PASSWORD` from `bmad-poc\.env`. Do not run `npm run db:seed` in
   `clinicflow-plain` before the demo: it would add its original accounts again, and every doctor would be listed twice.

4. Log in to both as the receptionist.
5. Choose the **demo day**: a Tuesday at least two days ahead with no appointments, such as 5 January 2027.

## The demo

### 1. The setup (2 min)

Say: "Same clinic, same goal, same starting project. One version was built from a single ticket. The other went
through BMAD: a brief, requirements and an architecture, each approved by me, then ten small stories."

### 2. The basics work in both (2 min)

1. **Plain:** Book appointment → patient **Testpatient, Avery** → **Dr. Aisha Rahman** → demo day → **9:00 AM** → **Book at 9:00 AM**.
2. **Plain:** choose patient **Samplesmith, Blake**, with the same doctor and day. 9:00 AM is no longer offered.
3. **BMAD:** Book appointment → Phone `312 555 0101` → **Find by phone** → **Book** next to Odalys Fenwick → Dr. Aisha Rahman, demo day, 09:00 → **Book**.
4. **BMAD:** **Choose another patient** → Phone `312 555 0103` → **Find by phone** → **Book** → same doctor, day and time → **Book**.
   It says **"Not booked: doctor busy."**

Say: "Neither version can double-book a doctor."

### 3. One patient, two doctors, same time (2 min)

1. **Plain:** choose **Testpatient, Avery** again → **Dr. Tom Becker** → demo day → **9:00 AM** → **Book**. It is booked.
2. **Plain:** Daily schedule → demo day. Avery is with two doctors at 9:00.
3. **BMAD:** **Choose another patient** → Phone `312 555 0101` → **Find by phone** → **Book** → **Dr. Tom Becker**, demo day, 09:00 → **Book**.
   It says **"Not booked: patient busy."**

Say: "Both tickets said only 'no double-booking'. The first BMAD step, the brief, settled that this means patients too."

### 4. The same patient registered twice (2 min)

1. **Plain:** Patients → **Register new patient** → Nina Demo, born 1990-01-01 → **Register patient**. Do it once more, then search
   `Demo`. She is there twice, without a warning.
2. **BMAD:** **Choose another patient** → Last name `Fenwick`, Date of birth 1984-03-12 → **Find by name**. She is found: the search
   comes first.
3. **BMAD:** **Register a new patient** anyway → First name `Odalys`, Phone `312 555 0101`, any made-up answers, and a contact phone
   such as `312 555 0121` → **Register**. It warns that she is **already registered**. Do not press "Register anyway".

### 5. A doctor takes a morning off (3 min)

1. **Plain:** Availability. There are only weekly hours, so one morning off cannot be entered.
2. **BMAD:** log in as the **doctor** → Availability → Time off: demo day 08:00 until 12:00 → **Add time off**.
   Odalys's 9:00 appointment appears under **"Booked outside availability"**.
3. **BMAD:** log in as the **receptionist** → Appointments → **Show day** next to Odalys → **Reschedule** → Start 14:00 →
   **Save new time**. The list is empty again.

### 6. Reminders (2 min)

1. **Plain:** Daily schedule. Someone has to press **Send due reminders**.
2. **BMAD:** log in as the **admin** → choose the demo day. "Reminders queued: 2" (email and SMS); the server sends them by itself.
3. **BMAD:** in a fifth PowerShell window:

   ```powershell
   cd C:\Users\syeda\code\bmad-poc
   uv --directory apps/api run pytest tests/test_reminder_scenario.py -q -k test_req_12
   ```

   It plays a week of 30 appointments and prints **"30/30 appointments correct, 0 ghost reminders, 0 duplicates"**.

Say: "I show the test because the clinic runs on Chicago time, so nothing falls due during our working day."

### 7. Patient names in the server log (1 min)

1. **Plain:** Patients → search `Avery` → show window 3. The log has a line with `GET /patients?q=Avery`.
2. **BMAD:** search a patient by phone → show window 1. The line says only `POST /patients/search`.

Say: "Our project rule says that patient names never go into logs. BMAD turned that rule into a check on every test."

### 8. Why BMAD caught these (3 min)

Follow "patient busy" from the first decision to the code. Open these in VS Code:

1. `docs/brief.md`, line 130: **D-7 — No double-booking, both ways**
2. `docs/prd.md`, line 105: **INV-2 — No patient clash**
3. `docs/architecture.md`, AD-2: how the database enforces it
4. `docs/initiative-clinicflow-mvp/tickets/epic-booking/tickets/story-receptionist-books-a-patient-without-clashes.md`
5. `apps/api/tests/test_booking.py`, `test_req_05_and_inv_2_patient_busy`
6. [Pull request #7](https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/7), approved and merged by a person

### 9. The numbers and the limits (3 min)

| | Plain | BMAD |
| --- | --- | --- |
| Pull requests | 1 (about 7,900 lines added) | 1 for planning, 10 for stories (about 700 to 2,100 lines each), 1 for the look |
| Working days | 24 Dec | 28 to 30 Dec |
| Questions to the owner | 7 | 18 while building, plus those in the planning phases |
| Plans approved before coding | 0 | 11 |
| Automated tests | 100 (97 API, 3 browser) | 330 (307 API, 23 browser) |
| Independent review | None recorded | 68 findings across the 11 tickets, handled before each merge |
| Rework requested by the owner | 0 | 2 |
| Owner's review time | Not recorded | Not recorded |

Say these openly:

- Plain was faster, needed less of my time, looked good from the start, and can edit a patient's details, which BMAD cannot.
- This is one trial by one person. BMAD went second, so it could profit from what was learned the first time.
- BMAD has known gaps too: if two people edit the same appointment, the last save wins without a warning.

**Suggested conclusion:** use plain prompting for small or throwaway work, and BMAD where a missed rule is
expensive, such as patient data and scheduling.

## Questions to expect

- **Is it ready for real patients?** No. All data is fictional, and the reminders go to a mock sender. A real provider first needs
  consent and opt-out rules (OQ-3 in the PRD).
- **Why do the two versions look alike?** Design was left out of the BMAD scope at first (owner decision, 2026-12-29), so its
  screens were bare. A separate ticket, CLIN-12, then matched them to the plain version. It changed only the look, so the
  differences in this demo come from the rules behind the screens.
- **Could plain prompting have got the same result?** Yes, if someone had thought of each case and asked for it. BMAD makes
  asking part of the process.

## Afterwards

1. Cancel the demo appointments in both versions, and remove the time off (BMAD, doctor, Availability).
2. Press Ctrl+C in each window.

For another run, choose a different Tuesday, because cancelled appointments stay in the list.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| "API status: unreachable" | Check that the API window still runs, and that window 3 has its `CORS_ORIGINS` line and window 4 its `VITE_API_URL` line |
| "Port 5173 (or 5174) is already in use" | Close the older window that uses it |
| Booking fails with "could not be confirmed" in BMAD | Run `npm run db:upgrade` in `bmad-poc` and try again |
| You are back at the login | The login has expired; log in again |
