---
key: CLIN-1
type: epic
title: Appointment booking MVP
status: In Progress
reporter: Clinic operations (mock)
priority: High
labels: [mvp, scheduling, intake]
source: drafted by agent from CLAUDE.md MVP scope + mock clinic profile; approved by human at intake gate
---

# CLIN-1: Appointment booking MVP

> **Mock data notice:** the clinic, people and numbers below are fictional, chosen to be
> realistic for a small outpatient clinic. No real patient data is used anywhere.

## Background

**Maple Grove Family Clinic** (fictional) is a small primary-care clinic. Today the
front desk books appointments with a paper diary and a shared spreadsheet. Because of this:

- double-bookings happen about 2–3 times a week, so patients wait or are sent away
- about 12% of patients don't show up, because nobody reminds them
- new patients fill in a paper intake form in the waiting room, and receptionists
  then type it in again by hand
- doctors can't see their day's schedule until they reach the front desk

## Clinic profile (mock)

| Item | Value |
| --- | --- |
| Location / time zone | Single site, `America/Chicago` |
| Opening hours | Mon–Fri 08:00–17:00, Sat 09:00–13:00, closed Sun |
| Staff | 1 practice manager (ADMIN), 3 doctors (DOCTOR), 2 receptionists (RECEPTIONIST) |
| Doctors | Dr. Aisha Rahman (family medicine), Dr. Tom Becker (family medicine), Dr. Lucia Moreno (pediatrics) |
| Visit lengths | Standard 15 min, new-patient 30 min |
| Volume | ~60 appointments/day, ~1,800 active patients |
| Bookings | Made by receptionists, by phone or in person; patients do **not** log in |

## Goal

Receptionists can register patients, capture intake, and book, reschedule or cancel
appointments against real doctor availability, with no double-booking possible.
Doctors and staff see the day's schedule at a glance. Patients get automatic reminders.

## In scope

1. Staff login with roles ADMIN, DOCTOR, RECEPTIONIST
2. Patient registration + digital intake form (filled in by the receptionist)
3. Doctor availability (working hours / bookable slots)
4. Book, reschedule, cancel an appointment, with double-booking prevented
5. Daily appointment dashboard
6. Reminder notifications (email/SMS) through a **mock** sender only

## Out of scope

Payments, insurance, billing; patient self-service portal / patient login; clinical notes,
EMR, HL7/FHIR; ML or decision support; multiple clinic sites; real email/SMS providers.

## Success measures (targets for the pilot)

- 0 double-bookings
- a receptionist can book a known patient in under 60 seconds
- no-show rate falls from 12% toward 8% (measured through mock reminder sends)
- intake is no longer typed in twice

## Compliance / safety

Synthetic data only. Bcrypt passwords, expiring JWTs, a role check on every route, an audit
log for appointment create/update/cancel, and no patient personal fields in logs.

## Open questions (to resolve before or during delivery)

- Q1. When are reminders sent: 24 h before, 2 h before, or both? Email, SMS, or both?
- Q2. Can a DOCTOR edit their own availability, or only an ADMIN or a receptionist?
- Q3. Cancellation rules: is a reason required? Is a late cancellation flagged?
- Q4. What does the dashboard show for each role (doctor = own day; front desk = all doctors)?
- Q5. Are walk-ins or double-length visits booked as one appointment or several slots?
- Q6. Which intake fields are required (reason for visit, allergies, medications,
  emergency contact, …)?

## Activity

- 2026-12-24 — Drafted from CLAUDE.md MVP scope with mock clinic profile; approved by human
  at intake gate.
- 2026-12-28 — BMAD track started on branch `feature/CLIN-1-appointment-booking-mvp`. Status → In Progress. Phase 1 (Analyst) starting.
- 2026-12-28 13:39 — Phase 1 (Analyst, Mary) done: [brief](../../brief.md) approved by human (APPROVED). 14 decisions (D-1..D-14), 5 open questions (OQ-1..OQ-5) carried to the PRD. Rework cycles: 0. Next: Phase 2 (PM).
- 2026-12-29 17:51 — Phase 2 (PM, John) done: [PRD](../../prd.md) approved by human (APPROVED). OKR-1..3, INV-1..10, epics E01–E06 (build order E01→E04→E02→E03→E05→E06); OQ-1..5 resolved on owner's delegation; OQ-6..8 handed on. BMAD initiative `initiative-clinicflow-mvp` created. Rework cycles: 0. Next: Phase 3 (Architect).
- 2026-12-29 — Phase 3 (Architect, Winston) done: [architecture](../../architecture.md) approved by human (APPROVED). AD-1..AD-14; OQ-6 settled (weekly hours + time-off; no-clash enforced by DB exclusion constraints, 409 on clash); OQ-7 settled (UTC storage, America/Chicago display, elapsed-hour reminders); 3 self-review gaps fixed before the gate. Rework cycles: 0. Next: Phase 4 (Product Owner, stories; OQ-8).
- 2026-12-29 — Phase 4 (Product Owner, Sofia) done: [initiative ticket tree](../../initiative-clinicflow-mvp/initiative-clinicflow-mvp.md) approved by human (APPROVED). 6 epics adopted verbatim from the PRD Epic map; OQ-8 settled as 10 stories, keys CLIN-2..CLIN-11, each with numbered EARS criteria and a verification table; UX phase skipped (owner); 4 assumptions confirmed as decisions. Rework cycles: 0. Next: Phase 5 (Dev), starting with CLIN-2.
- 2026-12-29 — Phase 5 (Dev) CLIN-2: plan approved by human (APPROVED); staff login, role check, seed and web login built on `feature/CLIN-2-staff-login`. Owner decisions: the BMAD track builds from the shared baseline, not from the plain-track code in `main`; the admin-only page is a read-only staff list; menus show built screens only. Rework cycles: 0. Independent review: 7 findings fixed. Approved by human (APPROVED); CLIN-2 → In Review, PR into `bmad/main`: https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/5
- 2026-12-29 — CLIN-2 → Done: PR #5 merged into `bmad/main` by the human.
- 2026-12-29 — Phase 5 (Dev) CLIN-3: plan approved by human (APPROVED); create and disable staff accounts built on `feature/CLIN-3-staff-accounts`. Owner decisions: an ADMIN cannot disable their own account; new passwords have at least 8 characters. Rework cycles: 0. Independent review: 7 findings fixed. Approved by human (APPROVED); CLIN-3 → In Review, PR into `bmad/main`: https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/6
- 2026-12-29 — CLIN-3 → Done: PR #6 merged into `bmad/main` by the human.
- 2026-12-29 — Phase 5 (Dev) CLIN-4: plan approved by human (APPROVED); clash-free booking built on `feature/CLIN-4-book-appointment`. Owner decisions: bookings that start in the past are refused; a doctor is a staff account, with no `doctors` table. Rework cycles: 0. Independent review: 5 findings fixed. Approved by human (APPROVED); CLIN-4 → In Review, PR into `bmad/main`: https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/7
- 2026-12-30 — CLIN-4 → Done: PR #7 merged into `bmad/main` by the human on 2026-12-29.
- 2026-12-30 — Phase 5 (Dev) CLIN-5: plan approved by human (APPROVED); reschedule, cancel and a list by date built on `feature/CLIN-5-reschedule-cancel`. Owner decisions: appointments are found on a plain list by date; an appointment that has started cannot be changed. Independent review: 8 findings, all fixed except one gap that is deferred (`docs/initiative-clinicflow-mvp/deferred-work.md`). 141 pytest + 12 Playwright passing. Rework cycles: 0. PR approved by human and opened: #8 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/8). In Review.
- 2026-12-30 — CLIN-5 → Done: PR #8 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-6: plan approved by human (APPROVED); patient search, registration with intake and the duplicate warning built on `feature/CLIN-6-patient-intake`. Owner decision: search replaces the list of all patients. The timed OKR-1 and OKR-2 checks stay with the product owner at release. Independent review: 7 findings, all fixed; the owner set 1900 as the earliest birth year. Rework cycles: 1 (that limit, added at the approval). PR approved by human and opened: #9 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/9). In Review.
- 2026-12-30 — CLIN-6 → Done: PR #9 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-7: plan approved by human (APPROVED); weekly hours per doctor built on `feature/CLIN-7-weekly-hours`, and booking reads them. Owner decision: a doctor without weekly hours cannot be booked. Independent review: 5 findings, 4 fixed, 1 deferred (`docs/initiative-clinicflow-mvp/deferred-work.md`). Rework cycles: 0. PR approved by human and opened: #10 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/10). In Review.
- 2026-12-30 — CLIN-7 → Done: PR #10 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-8: plan approved by human (APPROVED); time off and the list of appointments outside availability built on `feature/CLIN-8-time-off`. Owner decisions: time off can be removed; the list appears where hours are changed and on the Appointments page. Independent review: 3 findings, all fixed. 239 pytest + 17 Playwright passing. Rework cycles: 0. PR approved by human and opened: #11 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/11). In Review.
- 2026-12-30 — CLIN-8 → Done: PR #11 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-9: plan approved by human (APPROVED); a landing page per role, free times and daily counts built on `feature/CLIN-9-daily-views`. Owner decisions: doctors see the reason given at registration; counts are of the appointments scheduled for the day. Independent review: 8 findings, 7 fixed, 1 deferred (`docs/initiative-clinicflow-mvp/deferred-work.md`). 254 pytest + 20 Playwright passing. Rework cycles: 0. PR approved by human and opened: #12 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/12). In Review.
- 2026-12-30 — CLIN-9 → Done: PR #12 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-10: plan approved by human (APPROVED); the `reminders` table, the planner, the mock sender and the scheduler built on `feature/CLIN-10-standard-reminders`. Owner decisions: the basic reschedule, cancel and no-email rules come forward from CLIN-11; overdue reminders are sent late until the appointment starts. Independent review: 5 findings, all fixed. 278 pytest + 20 Playwright passing. Rework cycles: 0. PR approved by human and opened: #13 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/13). In Review.
- 2026-12-30 — CLIN-10 → Done: PR #13 merged into `bmad/main` by the human.
- 2026-12-30 — Phase 5 (Dev) CLIN-11: plan approved by human (APPROVED); short-notice reminders, at most one send, and the scored scenario built on `feature/CLIN-11-reminder-edge-cases`. Owner decision: a change of doctor or length alone brings no second reminder. OKR-3 scenario: 30 of 30 correct, 0 ghost reminders, 0 duplicates, also over 10 restarts. Independent review: 5 low findings, all fixed. 307 pytest + 20 Playwright passing. Rework cycles: 0. PR approved by human and opened: #14 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/14). In Review.
- 2026-12-30 — CLIN-11 → Done: PR #14 merged into `bmad/main` by the human. All stories CLIN-2 to CLIN-11 are merged. Open: the timed runs for OKR-1 and OKR-2, and the review minutes and "AC met 1st try" in `docs/metrics.md`.
