---
title: "ClinicFlow — Appointment booking MVP"
template: brief
label: "Product Brief"
version: 1.4.0
status: final
jira: CLIN-1
created: "2026-12-28"
updated: "2026-12-28"
sources:
  - docs/tickets/inbox/CLIN-1.md
  - CLAUDE.md
---

# ClinicFlow — Appointment booking MVP

> Mock data notice: the clinic, staff and figures are fictional (see [CLIN-1](tickets/inbox/CLIN-1.md)).
> Synthetic data only.

## Executive summary

ClinicFlow is a staff-only web app that replaces the paper diary and shared spreadsheet at
Maple Grove Family Clinic, a fictional single-site primary-care clinic with 3 doctors,
2 receptionists and about 60 appointments a day. Receptionists register patients, capture
intake once, and book, reschedule or cancel appointments against each doctor's own
availability. Doctors and the practice manager see the day at a glance, and patients get a
reminder by email and SMS.

The clinic's most damaging problem is double-booking: patients wait or are sent away 2–3 times
a week. v1 makes that impossible, for doctors and for patients, and enforces it in the data
itself rather than in a receptionist's attention. Around it, v1 removes the re-typing of paper
intake and gives every role a view of its own day.

v1 succeeds when there are zero double-bookings, a known patient is booked in under a minute,
every eligible appointment has its reminder queued on time, and intake is never typed twice.
Reminders go through a mock sender in this build; the real no-show reduction is measured in a
later pilot with a real provider.

## Problem

Maple Grove Family Clinic books with a paper diary and a shared spreadsheet. The ticket reports
four costs:

- double-bookings about 2–3 times a week, so patients wait or are sent away
- about 12% no-shows, because nobody reminds patients
- paper intake that receptionists then type in again by hand
- doctors can't see their day until they reach the front desk

**Priority:** double-booking matters most. It harms patients directly, and software can remove
it completely. If something has to slip, double-booking prevention does not.

## Solution

A staff-only web app, used at the front desk and in consulting rooms:

- Receptionists search for the caller first, register them if new with a duplicate warning
  (D-10), and capture intake once, digitally (D-11).
- Each doctor maintains their own availability; an admin can also edit it, to cover absences
  (D-3, D-4).
- Receptionists book, reschedule and cancel. The system refuses any booking that overlaps an
  existing appointment for the same doctor **or** the same patient (D-7).
- A new-patient visit is one 30-minute appointment and a standard visit is 15 minutes; walk-ins
  take the next free slot like any other booking (D-8, D-9).
- Every cancellation needs a reason; one made less than 24 hours before the start is flagged
  late (D-5, D-6).
- Patients get an email and SMS reminder 24 hours before, or 2 hours before when booked at short
  notice (D-1, D-2).
- Each role opens on its own daily view (D-12).

## What makes it different

The realistic alternatives are the status quo (paper plus spreadsheet) or a generic online
booking tool. ClinicFlow's edge is focus rather than features:

- **Double-booking is impossible by construction**, for patients as well as doctors; a generic
  calendar typically checks only the resource being booked.
  [ASSUMPTION: no market comparison was done; this is a design intent, not a researched claim]
- **Intake lives with the booking**, so the paper form and the re-typing both go away.
- **Built for a regulated setting from day one:** role checks on every action, an audit trail
  for every appointment change, and no patient details in logs.

## Who it serves

- **Receptionists (2), primary.** They take bookings by phone or in person, often with a caller
  waiting. Great looks like: find the patient, pick a free slot, confirm, all in under a minute,
  with no risk of a clash.
- **Doctors (3).** They want their own day, with each patient's visit type and reason for visit,
  before they start. They own their availability.
- **Practice manager (1, ADMIN).** Manages staff accounts, covers doctor absences, and watches
  simple daily counts.
- **Patients** benefit from reminders and no double-bookings but never log in.

## Success criteria

PoC targets (checkable in this build):

- 0 double-bookings: no doctor and no patient ever holds two overlapping appointments
- a receptionist books a known patient in under 60 seconds, from search to confirmed booking
  [ASSUMPTION: measured by timing a scripted run of the booking flow in the browser]
- every eligible appointment has its reminder queued and recorded by the mock sender at the
  right time
- intake is captured once, digitally, and never re-typed

Deferred to a real pilot (needs a real email/SMS provider): no-show rate falls from 12% toward 8%.

## Scope

**In v1:** staff login with roles (ADMIN, DOCTOR, RECEPTIONIST); patient search and registration
with a duplicate warning; digital intake; doctor availability; book / reschedule / cancel with
no double-booking; per-role daily dashboard; reminders through a mock sender.

**Out of v1:** payments, insurance, billing; patient portal or patient login; clinical notes,
EMR, HL7/FHIR; ML or decision support; more than one site; real email/SMS providers.

**Safety rules (non-negotiable):** synthetic data only; bcrypt passwords; expiring JWTs; a role
check on every route; an audit log for appointment create/update/cancel; no patient personal
fields in logs.

## Decisions carried to the PRD

Confirmed by the human (2026-12-28):

- **D-1 — Reminder timing:** one reminder 24 h before, by email and SMS, via the mock sender.
- **D-2 — Short-notice reminder:** an appointment booked less than 24 h ahead gets its reminder
  2 h before the start instead.
- **D-3 — Availability owner:** a doctor edits their own availability.
- **D-4 — Admin cover:** an ADMIN may also edit any doctor's availability.
- **D-5 — Cancellation reason:** every cancellation requires a reason.
- **D-6 — Late cancellation:** a cancellation less than 24 h before the start is flagged late.
- **D-7 — No double-booking, both ways:** neither a doctor nor a patient may hold two
  overlapping appointments.
- **D-8 — Visit length:** standard 15 min; new-patient 30 min as one appointment.
- **D-9 — Walk-ins:** booked as a normal appointment in the next free slot; no separate queue.
- **D-10 — Duplicate check:** search by last name + date of birth or by phone before
  registering; warn (not block) on a matching first name, last name and date of birth.
- **D-11 — Intake fields:** required: first and last name, date of birth, phone, reason for
  visit, allergies ("none known" allowed), emergency contact name and phone. Optional: email,
  address, current medications, known conditions.
- **D-12 — Dashboards:** receptionist = all doctors' day with free slots and quick actions;
  doctor = own day with visit type and reason; admin = everything plus daily counts
  (appointments, cancellations, late cancellations, reminders queued).
- **D-13 — Priority:** double-booking prevention is the one thing v1 must get right.
- **D-14 — Reminder success measure:** "reminder queued and recorded at the right time", not a
  no-show rate.

## Vision

If the pilot works, the natural next steps are the ones v1 deliberately leaves out: a real
email/SMS provider to measure the no-show reduction, patient self-booking, and more than one
site. [ASSUMPTION: order and appetite for these are not yet discussed]

## Open questions

- **OQ-1 — Arrival / no-show marking:** should receptionists mark appointments "arrived" or
  "no-show" in v1? It is needed to measure no-shows in a later pilot but is not in the ticket.
  Owner: human, at the PRD gate.
- **OQ-2 — Very short notice:** what happens to the reminder when an appointment is booked less
  than 2 h ahead? [ASSUMPTION: no reminder is sent] Owner: PM.
- **OQ-3 — Contact consent:** should the patient record hold a reminder opt-out or a preferred
  channel? Common practice for SMS; not raised in the ticket. Owner: PM.
- **OQ-4 — Missing email:** a patient with no email gets the SMS reminder only.
  [ASSUMPTION] Owner: PM.
- **OQ-5 — Rescheduling:** does a reschedule replace the pending reminder with one for the new
  time, and does a reschedule less than 24 h before the start count as a late cancellation?
  [ASSUMPTION: yes to the first; no to the second] Owner: PM.
