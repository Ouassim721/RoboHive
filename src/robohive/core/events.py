"""Journal d'événements en langage clair.

[Cours SMA — défi « débogage et monitoring » de l'IAD] Dans un système distribué il est difficile de
comprendre qui a fait quoi : chaque décision importante laisse ici une phrase lisible, affichée en
direct dans l'interface et conservée pour les mesures.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Event:
    """Un fait daté : `kind` sert au filtrage, `text` est la phrase affichée, `data` les détails."""

    id: int
    tick: int
    clock: str
    kind: str
    text: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Version sérialisable en JSON."""
        return asdict(self)


class EventLog:
    """Mémoire bornée des derniers événements, avec comptage total par type."""

    def __init__(self, capacity: int = 600) -> None:
        self.events: deque[Event] = deque(maxlen=capacity)
        self.counts: Counter[str] = Counter()
        self._next_id = 1

    def add(self, tick: int, clock: str, kind: str, text: str, **data: Any) -> Event:
        """Enregistre un événement et le renvoie."""
        event = Event(self._next_id, tick, clock, kind, text, data)
        self._next_id += 1
        self.events.append(event)
        self.counts[kind] += 1
        return event

    def since(self, last_id: int) -> list[Event]:
        """Événements plus récents que `last_id` (diffusion incrémentale vers l'interface)."""
        return [e for e in self.events if e.id > last_id]
