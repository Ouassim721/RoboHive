"""Camions entrants et sortants (F4).

[Cours SMA — agent réactif] Un camion ne planifie rien : il réagit à l'heure et à l'état du quai
(« si c'est l'heure, j'arrive ; si je suis vide, je pars ») et en informe le gestionnaire de quais.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.communication.acl import Performative

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class InboundTruck(mesa.Agent):
    """Camion de livraison de palettes. États : en_route, attente, a_quai, parti."""

    def __init__(self, model: WarehouseEngine, number: int, arrival: int, planned: int) -> None:
        super().__init__(model)
        self.name = f"CE{number:02d}"
        self.number, self.arrival, self.planned = number, arrival, planned
        self.state = "en_route"
        self.dock: int | None = None
        self.pallets: list[int] = []
        self.total = 0

    def step(self) -> None:
        """Réagit à l'heure et au contenu restant."""
        if self.state == "en_route" and self.model.tick >= self.arrival:
            self.state = "attente"
            delay = round((self.arrival - self.planned) * self.model.config.tick_seconds / 60)
            self.model.send(Performative.INFORM, self.name, "quais", ontology="quai",
                            content={"evenement": "arrive", "camion": self.number, "retard_min": delay})
        elif self.state == "a_quai" and not self.pallets:
            busy = any(t.truck == self.number for t in self.model.inventory.tasks.values())
            if not busy:
                self.state = "parti"
                self.model.send(Performative.INFORM, self.name, "quais", ontology="quai",
                                content={"evenement": "vide", "camion": self.number})


class OutboundTruck(mesa.Agent):
    """Camion d'expédition d'un transporteur : il part à l'heure, chargé ou non."""

    GAP_MINUTES = 5  # temps entre un départ et l'arrivée du camion suivant (hypothèse de simulation)

    def __init__(self, model: WarehouseEngine, carrier: int, first_departure: int, period: int) -> None:
        super().__init__(model)
        self.name = f"CS{carrier + 1}"
        self.carrier, self.departure, self.period = carrier, first_departure, period
        self.parcels: list[int] = []
        self.present = True

    def next_departure(self, after: int) -> int:
        """Premier départ à partir de l'instant `after` (le planning est périodique)."""
        departure = self.departure
        while departure < after:
            departure += self.period
        return departure

    def step(self) -> None:
        """Part à l'heure prévue, puis est remplacé par le camion suivant."""
        tick = self.model.tick
        if self.present and tick >= self.departure:
            self.model.dock_manager.ship(self)
            self.present = False
            self.departure += self.period
        elif not self.present:
            gap = self.model.clock.ticks(self.GAP_MINUTES)
            self.present = tick >= self.departure - self.period + gap
