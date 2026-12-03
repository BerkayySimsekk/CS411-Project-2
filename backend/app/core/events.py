from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any, Callable

from sqlalchemy.orm import Session

logger = logging.getLogger("hrm.events")

EventHandler = Callable[[dict[str, Any], Session | None], None]


@dataclass
class DomainEventRecord:
    event_name: str
    payload: dict[str, Any]
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class EventBus:
    """
    Lightweight in-process publish/subscribe bus for cross-module decoupling.

    Example event names:
      - "leave.submitted"
      - "candidate.hired"
      - "employee.offboarding_started"
      - "workflow.submitted"
      - "survey.submitted"
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._recent_events: list[DomainEventRecord] = []

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

    def publish(
        self,
        event_name: str,
        payload: dict[str, Any],
        db: Session | None = None,
    ) -> None:
        record = DomainEventRecord(event_name=event_name, payload=payload)
        self._recent_events.append(record)
        if len(self._recent_events) > 200:
            self._recent_events.pop(0)

        handlers = self._subscribers.get(event_name, [])
        for handler in handlers:
            try:
                handler(payload, db)
            except Exception as exc:  # pragma: no cover - defensive isolation
                logger.exception(
                    "Error in subscriber %s for event '%s': %s",
                    getattr(handler, "__name__", str(handler)),
                    event_name,
                    exc,
                )

    @property
    def recent_events(self) -> list[DomainEventRecord]:
        return list(self._recent_events)


event_bus = EventBus()
