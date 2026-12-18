"""Superviseur humain : surveille la flotte et garde la main (F11, §11.2).

« L'humain garde la main » : l'arrêt d'urgence fige tous les robots et n'est jamais déclenché ni annulé
par le logiciel. Le superviseur peut aussi affecter une tâche lui-même (bouton de l'interface).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.agents.humans.body import HumanBody
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class SupervisorAgent(mesa.Agent):
    """Personne en salle de contrôle."""

    is_human = True
    role = "superviseur"
    walking = False

    def __init__(self, model: WarehouseEngine, index: int, cell: Cell) -> None:
        super().__init__(model)
        self.name = f"S{index + 1}"
        self.body = HumanBody.create(model.config.humans, model.clock, index + 1)
        self.intention = "Je surveille la flotte"
        model.grid.place_agent(self, cell)

    def step(self) -> None:
        """Résume en une phrase ce qui mérite son attention."""
        broken = [r.name for r in self.model.robots.values() if r.broken]
        if self.model.traffic.safety.emergency_stop:
            self.intention = "Arrêt d'urgence enclenché"
        elif broken:
            self.intention = f"Je suis la panne de {', '.join(broken)}"
        else:
            self.intention = "Je surveille la flotte"

    def emergency_stop(self, active: bool) -> None:
        """Enclenche ou relâche l'arrêt d'urgence de toute la flotte."""
        self.model.traffic.safety.emergency_stop = active
        self.model.log("securite", "Arrêt d'urgence enclenché par le superviseur" if active
                       else "Arrêt d'urgence levé par le superviseur")
