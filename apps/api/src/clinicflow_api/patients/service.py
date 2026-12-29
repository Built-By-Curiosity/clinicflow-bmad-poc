from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.patients.models import Patient


def list_patients(db: Session) -> list[Patient]:
    order = (Patient.last_name, Patient.first_name, Patient.id)
    return list(db.scalars(select(Patient).order_by(*order)))


def lock_patient(db: Session, patient_id: int) -> bool:
    """Hold the patient until the transaction ends. False when there is no such patient."""
    query = select(Patient.id).where(Patient.id == patient_id).with_for_update(key_share=True)
    return db.scalar(query) is not None
