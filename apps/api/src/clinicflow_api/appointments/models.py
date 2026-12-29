from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base

DOCTOR_CLASH = "ex_appointments_doctor_clash"
PATIENT_CLASH = "ex_appointments_patient_clash"


class AppointmentStatus(StrEnum):
    BOOKED = "booked"
    CANCELLED = "cancelled"


class AuditAction(StrEnum):
    CREATED = "created"


def _no_overlap(column: str, name: str) -> ExcludeConstraint:
    """No two booked rows with the same `column` may overlap. Touching visits are fine."""
    return ExcludeConstraint(
        (text(column), "="),
        (text("tstzrange(starts_at, ends_at)"), "&&"),
        where=text("status = 'booked'"),
        using="gist",
        name=name,
    )


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        _no_overlap("doctor_id", DOCTOR_CLASH),
        _no_overlap("patient_id", PATIENT_CLASH),
        CheckConstraint(
            "ends_at - starts_at IN (interval '15 minutes', interval '30 minutes')",
            name="ck_appointments_length",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    # A doctor is a staff user with role DOCTOR; the service checks the role.
    doctor_id: Mapped[int] = mapped_column(ForeignKey("staff_users.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(
            AppointmentStatus,
            name="ck_appointments_status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [s.value for s in statuses],
        )
    )

    @property
    def length_minutes(self) -> int:
        return int((self.ends_at - self.starts_at).total_seconds() // 60)


class AuditEntry(Base):
    """One appointment change. Ids and field names only, and never updated or deleted (AD-8)."""

    __tablename__ = "audit_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("staff_users.id"))
    action: Mapped[str] = mapped_column(String(20))
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    changed_fields: Mapped[list[str]] = mapped_column(ARRAY(Text))
