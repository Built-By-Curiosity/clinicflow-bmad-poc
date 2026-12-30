from sqlalchemy.orm import Session


def plan_for_appointment(db: Session, appointment_id: int) -> None:
    """Called when an appointment is booked or moved, in the same transaction.

    Does nothing until E06 plans real reminders (AD-10).
    """


def cancel_for_appointment(db: Session, appointment_id: int) -> None:
    """Called when an appointment is cancelled, in the same transaction. Does nothing until E06."""


def queued_count(db: Session, appointment_ids: set[int]) -> int:
    """How many reminders of these appointments wait to be sent. None until E06 plans them."""
    return 0
