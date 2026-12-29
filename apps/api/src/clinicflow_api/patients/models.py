from datetime import date

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base


class Patient(Base):
    """The minimal record booking needs. E02 adds intake without renaming these columns."""

    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[date]
    phone: Mapped[str] = mapped_column(String(20))
