from collections import defaultdict
from threading import Lock

from overlay.domain.models import SessionEvent


class SessionEventBus:
    def __init__(self) -> None:
        self._events: dict[str, list[SessionEvent]] = defaultdict(list)
        self._counters: dict[str, int] = defaultdict(int)
        self._lock = Lock()

    def publish(self, session_id: str, event_type: str, payload: dict | None = None) -> SessionEvent:
        with self._lock:
            self._counters[session_id] += 1
            event = SessionEvent(
                cursor=self._counters[session_id],
                session_id=session_id,
                event_type=event_type,
                payload=payload or {},
            )
            self._events[session_id].append(event)
            return event

    def list_events(self, session_id: str, after: int = 0) -> tuple[list[SessionEvent], int]:
        with self._lock:
            events = [event for event in self._events.get(session_id, []) if event.cursor > after]
            next_cursor = self._counters.get(session_id, 0)
            return events, next_cursor
