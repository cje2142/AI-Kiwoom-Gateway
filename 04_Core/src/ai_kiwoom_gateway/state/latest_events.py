"""Latest canonical-event state with monotonic Raw lineage protection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass
class LatestEventState:
    _events: dict[tuple[str, str | None], dict[str, Any]] = field(
        default_factory=dict
    )

    def ingest(self, event: Mapping[str, Any]) -> bool:
        event_type = str(event.get("event_type", ""))
        if not event_type:
            raise ValueError("event_type is required")
        symbol = event.get("symbol")
        lineage = event.get("lineage")
        if not isinstance(lineage, Mapping):
            raise ValueError("lineage is required")
        store_sequence = int(lineage["store_sequence"])

        key = (event_type, symbol)
        previous = self._events.get(key)
        if previous is not None:
            previous_sequence = int(previous["lineage"]["store_sequence"])
            if store_sequence <= previous_sequence:
                return False

        self._events[key] = dict(event)
        return True

    def get(
        self,
        event_type: str,
        symbol: str | None,
    ) -> dict[str, Any] | None:
        value = self._events.get((event_type, symbol))
        return dict(value) if value is not None else None

    def clear_symbol(self, symbol: str) -> None:
        for key in [key for key in self._events if key[1] == symbol]:
            del self._events[key]
