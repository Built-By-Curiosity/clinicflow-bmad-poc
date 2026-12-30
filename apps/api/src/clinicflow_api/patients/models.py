from datetime import date

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base


class Patient(Base):
    """Who the patient is and how to reach them."""

    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[date]
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))


class Intake(Base):
    """The patient's intake answers (D-11), one set per patient."""

    __tablename__ = "intakes"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), unique=True)
    reason_for_visit: Mapped[str] = mapped_column(String(500))
    allergies: Mapped[str] = mapped_column(String(1000))
    emergency_contact_name: Mapped[str] = mapped_column(String(200))
    emergency_contact_phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(500))
    current_medications: Mapped[str | None] = mapped_column(String(1000))
    known_conditions: Mapped[str | None] = mapped_column(String(1000))
