from sqlalchemy.orm import Session


def plan_for_appointment(db: Session, appointment_id: int) -> None:
    """Called in the booking transaction. Does nothing until E06 plans real reminders (AD-10)."""
