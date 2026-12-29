from datetime import datetime, time

from sqlalchemy.orm import Session

from clinicflow_api.core.config import get_settings

_WEEKDAY = (time(8), time(17))
_SATURDAY = (time(9), time(13))
# Monday is 0; closed on Sunday.
_OPENING_HOURS = {**dict.fromkeys(range(5), _WEEKDAY), 5: _SATURDAY}


def is_bookable(db: Session, doctor_id: int, starts_at: datetime, ends_at: datetime) -> bool:
    """Whether the whole visit falls inside the doctor's availability.

    Until E03 every doctor works the clinic's opening hours, so `db` and `doctor_id` are unused.
    E03 replaces the body and keeps the signature (AD-4).
    """
    clinic_tz = get_settings().clinic_tz
    start, end = starts_at.astimezone(clinic_tz), ends_at.astimezone(clinic_tz)
    hours = _OPENING_HOURS.get(start.weekday())
    if hours is None or start.date() != end.date():
        return False
    opens, closes = hours
    return opens <= start.time() and end.time() <= closes
