from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from clinicflow_api.models import Base


class WeeklyHours(Base):
    """One range in which a doctor works every week, on the clinic's wall clock."""

    __tablename__ = "weekly_hours"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekly_hours_weekday"),
        CheckConstraint("end_time > start_time", name="ck_weekly_hours_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("staff_users.id"), index=True)
    weekday: Mapped[int] = mapped_column(SmallInteger)  # Monday is 0
    start_time: Mapped[time]
    end_time: Mapped[time]
