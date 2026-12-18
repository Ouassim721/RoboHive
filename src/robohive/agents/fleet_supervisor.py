"""Superviseur central de flotte : architecture client-serveur (A0, A1, A2, A5).

[Cours Architectures — client-serveur] « Simple, centralisé, facile à gérer, mais 1 panne = tout s'arrête. »
Les robots (clients) envoient leur état par `INFORM` ; le serveur calcule une affectation globale et envoie
des `REQUEST`. Sa connaissance de la flotte vient **uniquement** des messages reçus : si le réseau perd des
messages, ses croyances deviennent fausses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.allocation.base import RobotBelief
from robohive.communication.acl import Performative

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class FleetSupervisorAgent(mesa.Agent):
    """Affecte les tâches à toute la flotte depuis un point central."""

    name = "superviseur"

    def __init__(self, model: WarehouseEngine) -> None:
        super().__init__(model)
        self.beliefs: dict[str, RobotBelief] = {}
        self.sent: dict[int, tuple[str, int]] = {}  # tâche -> (robot sollicité, instant)

    def step(self) -> None:
        """Met à jour ses croyances ; à chaque cycle, calcule et envoie des affectations."""
        tick, cfg = self.model.tick, self.model.config.allocation
        for message in self.model.bus.receive(self.name):
            if message.ontology == "flotte":
                content = message.content
                self.beliefs[message.sender] = RobotBelief(message.sender, tuple(content["cell"]), content["soc"],
                                                           content["libre"], tick)
            elif message.performative is Performative.REFUSE:
                self._withdraw(message.content, message.sender)
        self.sent = {t: (r, at) for t, (r, at) in self.sent.items() if tick - at <= cfg.confirm_timeout_ticks}
        if tick % cfg.cycle_ticks == 1 % cfg.cycle_ticks:
            self._assign()

    def _withdraw(self, content: dict, robot: str) -> None:
        """Un robot a refusé : la tâche redevient proposable aussitôt."""
        self.sent = {t: (r, at) for t, (r, at) in self.sent.items() if r != robot}

    def _assign(self) -> None:
        """Calcule l'affectation avec la stratégie courante et envoie les ordres."""
        model, busy = self.model, {r for r, _ in self.sent.values()}
        fresh = 3 * model.config.allocation.cycle_ticks + model.config.network.latency_ticks
        free = [b for b in self.beliefs.values() if b.free and b.name not in busy and model.tick - b.seen <= fresh
                and b.name in model.robots]
        tasks = [t for t in model.inventory.open_tasks() if t.id not in self.sent]
        if not free or not tasks:
            return
        for task, robot in model.allocator.assign(tasks, free):
            self.sent[task.id] = (robot, model.tick)
            model.send(Performative.REQUEST, self.name, robot, {"tache": task.id, "type": task.kind.value})
