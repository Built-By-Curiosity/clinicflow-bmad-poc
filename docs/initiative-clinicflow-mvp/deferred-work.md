# Deferred work

- source_plan: `docs/initiative-clinicflow-mvp/tickets/epic-booking/tickets/story-receptionist-reschedules-or-cancels-plan.md`
  summary: Two receptionists who edit the same appointment at the same time overwrite each other without a warning.
  evidence: `POST /appointments/{id}/reschedule` does not know which version the form was opened with, so the last save wins. The audit trail records both changes. Fixing it needs a version check in the API contract, which no story asks for.

- source_plan: `docs/initiative-clinicflow-mvp/tickets/epic-availability/tickets/story-doctor-sets-weekly-hours-and-booking-honours-them-plan.md`
  summary: On the Weekly hours page, switching to another doctor or page drops unsaved edits without a warning.
  evidence: The form is rebuilt for each doctor and does not track unsaved changes. No story asks for a warning.
