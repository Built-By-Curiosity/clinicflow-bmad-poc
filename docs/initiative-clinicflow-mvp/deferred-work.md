# Deferred work

- source_plan: `docs/initiative-clinicflow-mvp/tickets/epic-booking/tickets/story-receptionist-reschedules-or-cancels-plan.md`
  summary: Two receptionists who edit the same appointment at the same time overwrite each other without a warning.
  evidence: `POST /appointments/{id}/reschedule` does not know which version the form was opened with, so the last save wins. The audit trail records both changes. Fixing it needs a version check in the API contract, which no story asks for.

- source_plan: `docs/initiative-clinicflow-mvp/tickets/epic-patients-intake/tickets/story-receptionist-finds-or-registers-a-patient-with-intake-plan.md`
  summary: A mistyped birth year such as 0085 is accepted, so a later search does not find the patient.
  evidence: `POST /patients` refuses only future dates of birth. No requirement gives an earliest one, and patients cannot be edited in v1.
