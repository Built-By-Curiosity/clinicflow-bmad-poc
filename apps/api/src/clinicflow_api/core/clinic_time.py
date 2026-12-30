from datetime import UTC, date, datetime, time, timedelta

from clinicflow_api.core.config import get_settings


def clinic_day(day: date) -> tuple[datetime, datetime]:
    """The instants at which a clinic-local date starts and ends (23 to 25 hours apart)."""
    clinic_tz = get_settings().clinic_tz
    midnights = (datetime.combine(d, time(), clinic_tz) for d in (day, day + timedelta(days=1)))
    start, end = (midnight.astimezone(UTC) for midnight in midnights)
    return start, end


def clinic_today(now: datetime) -> date:
    return now.astimezone(get_settings().clinic_tz).date()
