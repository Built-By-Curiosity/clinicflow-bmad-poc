from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, String, false
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base


class Role(StrEnum):
    ADMIN = "ADMIN"
    DOCTOR = "DOCTOR"
    RECEPTIONIST = "RECEPTIONIST"


class StaffUser(Base):
    __tablename__ = "staff_users"
    __table_args__ = (
        # Login lower-cases what is typed, so a mixed-case row could never log in.
        CheckConstraint("email = lower(email)", name="ck_staff_users_email_lowercase"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(
        Enum(
            Role,
            name="ck_staff_users_role",
            native_enum=False,
            create_constraint=True,
            length=20,
        )
    )
    password_hash: Mapped[str] = mapped_column(String(60))
    disabled: Mapped[bool] = mapped_column(default=False, server_default=false())
