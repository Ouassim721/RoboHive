"""Transporteur : comportement commun aux robots et aux préparateurs humains.

Une tâche est une suite d'étapes « aller à une case, y travailler, appliquer l'effet ». Que le
transporteur soit un robot ou une personne, cette mécanique est la même ; seuls changent le déplacement,
la vitesse, l'énergie et la fatigue. C'est ce qui permet de comparer équitablement les modes M1, M2 et M3.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import mesa

from robohive.orders.orders import Pallet, Stop, Task
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


@dataclass
class Cargo:
    """Ce que porte un transporteur : articles par commande, une palette, ou des colis."""

    items: dict[int, dict[int, int]] = field(default_factory=dict)
    pallet: Pallet | None = None
    parcels: list[int] = field(default_factory=list)

    @property
    def loaded(self) -> bool:
        """Vrai si quelque chose est transporté."""
        return bool(self.items or self.pallet or self.parcels)

    @property
    def units(self) -> int:
        """Nombre d'articles à l'unité transportés."""
        return sum(sum(lines.values()) for lines in self.items.values())


class Carrier(mesa.Agent):
    """Agent situé sur la grille, capable d'exécuter des tâches étape par étape."""

    model: WarehouseEngine

    def __init__(self, model: WarehouseEngine, name: str, cell: Cell) -> None:
        super().__init__(model)
        self.name = name
        self.task: Task | None = None
        self.queue: list[Task] = []
        self.stop_index = 0
        self.work_left: int | None = None
        self.cargo = Cargo()
        self.distance_empty = 0
        self.distance_loaded = 0
        self.tasks_done = 0
        model.grid.place_agent(self, cell)

    @property
    def stop(self) -> Stop | None:
        """Étape en cours de la tâche."""
        return self.task.stops[self.stop_index] if self.task else None

    @property
    def at_stop(self) -> bool:
        """Vrai si le transporteur est sur la case de son étape."""
        return self.stop is not None and self.pos == self.stop.cell

    def start_next(self) -> None:
        """Commence la prochaine tâche de la file, s'il y en a une."""
        if self.task is None and self.queue:
            self.task = self.queue.pop(0)
            self.stop_index, self.work_left = 0, None

    def work(self) -> bool:
        """Avance d'un pas le geste en cours. Renvoie vrai quand l'étape se termine."""
        stop = self.stop
        if stop is None or not self.at_stop:
            return False
        if self.work_left is None:
            self.work_left = self.model.operations.duration(self, stop)
        self.work_left -= 1
        if self.work_left > 0:
            return False
        self.work_left = None
        self.model.operations.apply(self, stop)
        self.stop_index += 1
        if self.stop_index >= len(self.task.stops):
            finished, self.task = self.task, None
            self.stop_index = 0
            self.tasks_done += 1
            self.model.operations.complete(self, finished)
        return True

    def drop_everything(self, reason: str) -> list[Task]:
        """Abandonne toutes ses tâches : elles retournent au tableau, la marchandise aussi."""
        released = []
        if self.task:
            self.model.operations.rollback(self, self.task)
            released.append(self.task)
        released.extend(self.queue)
        self.task, self.queue, self.stop_index, self.work_left = None, [], 0, None
        for task in released:
            self.model.release_task(task, self.name, reason)
        return released

    def remaining_cells(self) -> tuple[int, Cell]:
        """Distance restante jusqu'à la fin des tâches acceptées, et case d'arrivée."""
        cell, total = self.pos, 0
        stops = self.task.stops[self.stop_index:] if self.task else []
        for stop in [*stops, *(s for t in self.queue for s in t.stops)]:
            total += self.model.layout.distance(cell, stop.cell) + stop.duration
            cell = stop.cell
        return total, cell
