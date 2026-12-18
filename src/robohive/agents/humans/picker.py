"""Préparateur humain (modes manuel et mixte, F11-F12).

[Cours SMA — agent réactif, interaction indirecte] Il ne négocie pas : il lit la liste des tâches au tableau
(comme sur un terminal portable), prend la plus urgente, marche, prélève, puis recommence.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.agents.carrier import Carrier
from robohive.agents.humans.body import HumanBody
from robohive.agents.humans.walker import walk_toward
from robohive.orders.orders import Stop, TaskKind
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class HumanPickerAgent(Carrier):
    """Personne qui marche dans les allées avec un chariot."""

    is_human = True
    role = "preparateur"

    def __init__(self, model: WarehouseEngine, index: int, home: Cell) -> None:
        super().__init__(model, f"H{index + 1:02d}", home)
        self.home = home
        self.body = HumanBody.create(model.config.humans, model.clock, index)
        self.intention = "Je prends mon poste"

    @property
    def walking(self) -> bool:
        """Vrai si la personne est dans une zone où circulent les robots."""
        return self.model.layout.char(self.pos) != "H"

    @property
    def error_rate(self) -> float:
        """Taux d'erreur courant, lu par le poste d'emballage."""
        return self.body.error_rate

    def step(self) -> None:
        """Pause, choix d'une tâche, marche ou geste."""
        tick, body = self.model.tick, self.body
        if self.task is None and not self.queue:
            if body.on_break(tick) or body.take_break_if_due(tick, self.model.clock):
                self.intention = "En pause"
                walk_toward(self, body, self.home, self.model)
                return
            self._choose_task()
        self.start_next()
        if self.task is None:
            self.intention = "J'attends du travail"
            return
        body.work()
        self.intention = f"{self.task.label()}, étape {self.stop_index + 1}/{len(self.task.stops)}"
        if self.at_stop:
            self.work()
        else:
            walk_toward(self, body, self.stop.cell, self.model)

    def _choose_task(self) -> None:
        """Prend la tâche la plus urgente ; pour des commandes, en groupe plusieurs sur le chariot."""
        model, cfg = self.model, self.model.config.humans
        tasks = model.inventory.open_tasks()
        if model.robots:  # avec des robots, l'humain se limite au prélèvement
            tasks = [t for t in tasks if t.kind is TaskKind.PICK]
        if not tasks:
            return
        best = max(tasks, key=model.urgency)
        if best.kind is TaskKind.PICK:
            for other in sorted((t for t in tasks if t.kind is TaskKind.PICK and t is not best),
                                key=lambda t: model.layout.distance(best.first_cell, t.first_cell))[:8]:
                units = sum(s.units for s in best.stops + other.stops)
                if len(best.orders) + len(other.orders) <= cfg.cart_orders and units <= cfg.cart_units:
                    self._merge(best, other)
        if model.inventory.claim(best.id, self.name, model.tick):
            self.queue.append(best)
            model.on_assigned(best, self.name)

    def _merge(self, base, other) -> None:
        """Ajoute une commande au chariot."""
        final: Stop = base.stops[-1]
        stations = self.model.packing_stations
        stations[other.stops[-1].ref].planned -= 1
        stations[final.ref].planned += 1
        picks = [s for s in base.stops + other.stops if s.action == "pick"]
        base.stops = [*self.model.route_stops(picks, final.cell), final]
        base.orders += other.orders
        base.deadline = min(base.deadline, other.deadline)
        self.model.inventory.tasks.pop(other.id)
