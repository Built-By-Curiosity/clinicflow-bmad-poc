from collections.abc import Iterable
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from clinicflow_api.patients.models import Intake, Patient

# Any fixed number works, as long as nothing else in the database takes the same lock.
_REGISTRATION_LOCK = 6_000_001


class PossibleDuplicateError(Exception):
    """Patients with the same first name, last name and date of birth exist."""

    def __init__(self, matches: list[Patient]) -> None:
        super().__init__("possible duplicate")
        self.matches = matches


def find_by_name(
    db: Session, last_name: str, date_of_birth: date, first_name: str | None = None
) -> list[Patient]:
    query = select(Patient).where(
        func.lower(Patient.last_name) == func.lower(last_name),
        Patient.date_of_birth == date_of_birth,
    )
    if first_name is not None:
        query = query.where(func.lower(Patient.first_name) == func.lower(first_name))
    return list(db.scalars(query.order_by(Patient.first_name, Patient.id)))


def find_by_phone(db: Session, phone: str) -> list[Patient]:
    """Everyone with this number: a family often shares one."""
    order = (Patient.last_name, Patient.first_name, Patient.id)
    return list(db.scalars(select(Patient).where(Patient.phone == phone).order_by(*order)))


def register(db: Session, patient: Patient, intake: Intake, *, confirm_duplicate: bool) -> Patient:
    """Store a new patient with their intake, or raise when they may be registered already."""
    # Registrations take turns, or two equal ones at the same moment would both find no match.
    # A unique constraint cannot do this, because a confirmed duplicate is allowed (D-10).
    db.execute(select(func.pg_advisory_xact_lock(_REGISTRATION_LOCK)))
    if not confirm_duplicate:
        matches = find_by_name(db, patient.last_name, patient.date_of_birth, patient.first_name)
        if matches:
            raise PossibleDuplicateError(matches)
    db.add(patient)
    db.flush()
    intake.patient_id = patient.id
    db.add(intake)
    db.commit()
    return patient


def lock_patient(db: Session, patient_id: int) -> bool:
    """Hold the patient until the transaction ends. False when there is no such patient."""
    query = select(Patient.id).where(Patient.id == patient_id).with_for_update(key_share=True)
    return db.scalar(query) is not None


def patient_names(db: Session, ids: Iterable[int]) -> dict[int, str]:
    query = select(Patient).where(Patient.id.in_(ids))
    return {p.id: f"{p.first_name} {p.last_name}" for p in db.scalars(query)}


def reasons_for_visit(db: Session, ids: Iterable[int]) -> dict[int, str]:
    """What each patient gave as the reason at registration; none for a patient without intake."""
    query = select(Intake).where(Intake.patient_id.in_(ids))
    return {intake.patient_id: intake.reason_for_visit for intake in db.scalars(query)}


def has_email(db: Session, patient_id: int) -> bool:
    return bool(db.scalar(select(Patient.email).where(Patient.id == patient_id)))
