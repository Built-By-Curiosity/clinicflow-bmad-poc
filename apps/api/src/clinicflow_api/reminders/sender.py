from datetime import datetime
from typing import Protocol

from clinicflow_api.core.logging import get_logger
from clinicflow_api.reminders.models import Channel

log = get_logger(__name__)


class Sender(Protocol):
    def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
        """Returns when the message is accepted, and raises only when it is surely not."""


class MockSender:
    """Accepts every message and only logs it. No real provider until OQ-3 is settled."""

    def send(self, appointment_id: int, channel: Channel, at: datetime) -> None:
        meta = {
            "appointment_id": appointment_id,
            "channel": channel.value,
            "sent_at": at.isoformat(),
        }
        log.info("mock reminder sent", extra={"meta": meta})
