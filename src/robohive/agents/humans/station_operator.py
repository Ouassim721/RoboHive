"""Opérateur de poste goods-to-person (F12, mode hybride).

Le robot apporte le bac, la personne prélève et emballe sans marcher : c'est l'emploi « requalifié » central
du plan de transition (§11.1). Elle se fatigue bien moins qu'un préparateur qui marche.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.agents.humans.body import HumanBody
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class StationOperatorAgent(mesa.Agent):
    """Personne qui tient un poste d'emballage."""

    is_human = True
    role = "operateur"
    walking = False  # assis ou debout à son poste, protégé par une barrière

    def __init__(self, model: WarehouseEngine, index: int, cell: Cell) -> None:
        super().__init__(model)
        self.name = f"O{index + 1}"
        self.body = HumanBody.create(model.config.humans, model.clock, index)
        self.intention = "Au poste d'emballage"
        self.paused = False
        model.grid.place_agent(self, cell)

    @property
    def speed(self) -> float:
        """Vitesse d'emballage : nulle en pause, réduite par la fatigue."""
        return 0.0 if self.paused else self.body.speed_factor

    @property
    def error_rate(self) -> float:
        """Taux d'erreur courant."""
        return self.body.error_rate

    def worked(self) -> None:
        """Appelé par le poste à chaque pas d'emballage."""
        self.body.work()

    def step(self) -> None:
        """Gère les pauses."""
        tick = self.model.tick
        self.paused = self.body.on_break(tick) or self.body.take_break_if_due(tick, self.model.clock)
        self.intention = "En pause" if self.paused else "Au poste d'emballage"
