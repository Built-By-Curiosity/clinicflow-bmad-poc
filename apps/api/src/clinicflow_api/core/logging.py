"""Structured JSON logging.

Healthcare rule: never pass patient personal fields (name, phone, DOB, email)
to the logger - log record IDs only.
"""

import json
import logging
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": datetime.now(UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "meta", None)
        if isinstance(extra, dict):
            payload.update(extra)
        return json.dumps(payload)


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def error_meta(exc: Exception, skip_frames: int = 0) -> dict[str, str]:
    """The type and place of an error. Never its message, which may hold patient fields (INV-7)."""
    frames = traceback.extract_tb(exc.__traceback__)[skip_frames:]
    return {"error_type": type(exc).__name__, "where": _where(frames)}


def _where(frames: list[traceback.FrameSummary]) -> str:
    """File and line of the last step in our own code, or in any code when there is none."""
    package = Path(__file__).parents[1]
    for frame in reversed(frames):
        path = Path(frame.filename)
        if path.is_relative_to(package):
            return f"{path.relative_to(package).as_posix()}:{frame.lineno}"
    return f"{Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "unknown"
