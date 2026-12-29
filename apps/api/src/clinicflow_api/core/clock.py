"""The one source of "now". Services take a Clock so tests can choose the time."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

type Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def get_clock() -> Clock:
    """FastAPI dependency; tests override it."""
    return utc_now


ClockDep = Annotated[Clock, Depends(get_clock)]
