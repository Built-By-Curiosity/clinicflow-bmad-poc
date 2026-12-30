"""The background task that sends due reminders while the API runs (AD-10)."""

import asyncio
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from sqlalchemy.orm import Session

from clinicflow_api.core.clock import utc_now
from clinicflow_api.core.logging import error_meta, get_logger
from clinicflow_api.db import get_engine
from clinicflow_api.reminders.sender import MockSender
from clinicflow_api.reminders.service import send_due

log = get_logger(__name__)

# Half of the 60 seconds within which a reminder must be sent (OKR-3).
INTERVAL_SECONDS = 30.0


def _run_once(stop: threading.Event) -> None:
    with Session(get_engine()) as db:
        send_due(db, MockSender(), utc_now, stop.is_set)


async def _run_forever(stop: threading.Event) -> None:
    while True:
        try:
            await asyncio.to_thread(_run_once, stop)  # the database calls would block the API
        except Exception as exc:  # such as a database that is down; the next run tries again
            log.error("reminder run failed", extra={"meta": error_meta(exc)})
        await asyncio.sleep(INTERVAL_SECONDS)


@asynccontextmanager
async def scheduler_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    stop = threading.Event()
    task = asyncio.create_task(_run_forever(stop))
    log.info("reminder scheduler started")
    yield
    stop.set()  # cancelling the task does not end a run that is already in its thread
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
