"""Technicien de maintenance (F11, F13).

[Cours SMA — agent réactif] Il réagit aux alertes `INFORM` des robots en panne : il marche jusqu'au robot,
répare (ou apporte une batterie d'appoint), puis rentre à l'atelier. Il vérifie aussi les voyants au tableau
noir, ce qui le protège contre la perte d'une alerte.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.agents.humans.body import HumanBody
from robohive.agents.humans.walker import walk_toward
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine

BOOST_SOC = 30.0  # niveau apporté par la batterie d'appoint


class TechnicianAgent(mesa.Agent):
    """Répare les robots et dégage les allées bloquées."""

    is_human = True
    role = "technicien"

    def __init__(self, model: WarehouseEngine, index: int, home: Cell) -> None:
        super().__init__(model)
        self.name = f"T{index + 1}"
        self.home = home
        self.body = HumanBody.create(model.config.humans, model.clock, index)
        self.alerts: list[str] = []
        self.target: str | None = None
        self.spill: Cell | None = None
        self.work_left: int | None = None
        self.intention = "Disponible à l'atelier"
        model.grid.place_agent(self, home)

    @property
    def walking(self) -> bool:
        """À l'atelier, le technicien est derrière une barrière : pas de halo."""
        return self.pos != self.home

    def step(self) -> None:
        """Traite les alertes puis avance l'intervention en cours."""
        model = self.model
        for message in model.bus.receive(self.name):
            if message.sender not in self.alerts:
                self.alerts.append(message.sender)
        taken = {t.target for t in model.technicians if t is not self} | {t.spill for t in model.technicians
                                                                        if t is not self}
        if self.target is None and self.spill is None:
            broken = [r for r in model.robots.values() if r.broken and r.name not in taken]
            spills = [c for c in model.traffic.spills if c not in taken]
            if broken:
                # Ordre des alertes reçues ; une panne dont l'alerte s'est perdue passe en dernier.
                broken.sort(key=lambda r: self.alerts.index(r.name) if r.name in self.alerts else 99)
                self.target = broken[0].name
                self.intention = f"Je pars dépanner {self.target}"
                model.log("maintenance", f"{self.name} part dépanner {self.target}")
            elif spills:
                self.spill = spills[0]
                self.intention = "Je vais dégager l'allée"
        if self.target:
            self._repair()
        elif self.spill:
            self._clean()
        elif walk_toward(self, self.body, self.home, model):
            self.intention = "Disponible à l'atelier"

    def _repair(self) -> None:
        """Rejoint le robot, intervient, le remet en service."""
        model, robot = self.model, self.model.robots.get(self.target)
        if robot is None or not robot.broken:
            self.target = self.work_left = None
            return
        if not walk_toward(self, self.body, robot.pos, model, stop_before=True):
            return
        self.body.work()
        if self.work_left is None:
            flat = "plat" in robot.broken_reason
            self.work_left = model.config.work.boost if flat else model.config.work.repair
            self.intention = f"Je répare {robot.name}"
        self.work_left -= 1
        if self.work_left <= 0:
            robot.repair(BOOST_SOC)
            model.log("maintenance", f"{self.name} a remis {robot.name} en service", robot=robot.name)
            self.alerts = [a for a in self.alerts if a != robot.name]
            self.target = self.work_left = None

    def _clean(self) -> None:
        """Dégage un produit renversé."""
        if self.spill not in self.model.traffic.spills:
            self.spill = self.work_left = None
            return
        if not walk_toward(self, self.body, self.spill, self.model, stop_before=True):
            return
        self.work_left = (self.work_left or self.model.config.work.repair) - 1
        if self.work_left <= 0:
            self.model.traffic.spills.discard(self.spill)
            self.model.log("maintenance", f"{self.name} a dégagé l'allée {self.spill}")
            self.spill = self.work_left = None
