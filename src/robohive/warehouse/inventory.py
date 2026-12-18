"""Inventaire et tableau noir partagé (agent d'inventaire / WMS).

[Cours SMA — interaction indirecte : Blackboard] « Plusieurs agents déposent et recueillent des
informations dans une partie de l'environnement prévue à cet effet. » On y trouve :
- le stock et ses réservations ;
- les commandes, palettes et tâches ouvertes ;
- l'état publié par chaque robot et chaque station de recharge.

La règle d'or est la **conservation du stock** : `check_integrity` vérifie à tout moment que
stock initial + entrées = étagères + palettes en transit + articles prélevés.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import Any

import numpy as np

from robohive.orders.catalog import Catalog
from robohive.orders.orders import Order, Pallet, Stop, Task, TaskKind, TaskState
from robohive.warehouse.layout import Layout
from robohive.warehouse.shelves import Shelf


class Inventory:
    """Tableau noir : mémoire commune que les agents lisent et écrivent."""

    def __init__(self, layout: Layout, catalog: Catalog, assignment: list[int], capacity: int,
                 fill: tuple[float, float], rng: np.random.Generator) -> None:
        """`assignment[i]` est le SKU rangé dans la i-ème étagère (décidé par le slotting)."""
        self.layout, self.catalog = layout, catalog
        self.shelves = [Shelf(spot, sku, capacity) for spot, sku in zip(layout.shelves, assignment, strict=True)]
        for shelf in self.shelves:
            shelf.stock = int(capacity * rng.uniform(*fill))
        self.by_sku = {shelf.sku: shelf for shelf in self.shelves}
        self.initial_units = sum(s.stock for s in self.shelves)
        self.inbound_units = 0
        self.orders: dict[int, Order] = {}
        self.tasks: dict[int, Task] = {}
        self.pallets: dict[int, Pallet] = {}
        self.withdrawn: dict[int, int] = defaultdict(int)  # unités prélevées, par commande
        self.robot_status: dict[str, dict[str, Any]] = {}
        self.station_status: dict[str, dict[str, Any]] = {}
        self.misplaced_found = 0
        self._task_ids = itertools.count(1)
        self._pallet_ids = itertools.count(1)

    # --- Stock -----------------------------------------------------------------------------------
    def try_reserve(self, order: Order) -> bool:
        """Réserve toutes les lignes d'une commande, ou aucune (pas de réservation partielle)."""
        if any(self.by_sku[sku].available < units for sku, units in order.lines.items()):
            return False
        for sku, units in order.lines.items():
            self.by_sku[sku].reserved += units
        return True

    def withdraw(self, order_id: int, sku: int, units: int) -> bool:
        """Prélève des unités réservées. Renvoie vrai si un article mal rangé a été découvert."""
        shelf = self.by_sku[sku]
        found = self._correct_misplaced(shelf)
        shelf.stock -= units
        shelf.reserved -= units
        self.withdrawn[order_id] += units
        return found

    def give_back(self, order_id: int, sku: int, units: int) -> None:
        """Annule un prélèvement (robot en panne) : les unités sont remises et réservées à nouveau."""
        shelf = self.by_sku[sku]
        shelf.stock += units
        shelf.reserved += units
        self.withdrawn[order_id] -= units

    def _correct_misplaced(self, shelf: Shelf) -> bool:
        """Corrige l'inventaire quand le prélèvement révèle des articles au mauvais endroit."""
        corrected = False
        for real_sku, units in list(shelf.misplaced.items()):
            movable = min(units, max(0, shelf.available))  # ne jamais rompre une réservation
            if movable:
                shelf.stock -= movable
                self.by_sku[real_sku].stock += movable
                shelf.misplaced[real_sku] -= movable
                self.misplaced_found += movable
                corrected = True
            if shelf.misplaced[real_sku] == 0:
                del shelf.misplaced[real_sku]
        return corrected

    def store(self, pallet: Pallet) -> None:
        """Range une palette à l'emplacement décidé ; une erreur de catégorie y reste cachée."""
        target = pallet.target_sku if pallet.target_sku is not None else pallet.sku
        shelf = self.by_sku[target]
        shelf.stock += pallet.units
        shelf.incoming = max(0, shelf.incoming - pallet.units)
        if target != pallet.sku:
            shelf.misplaced[pallet.sku] = shelf.misplaced.get(pallet.sku, 0) + pallet.units
        del self.pallets[pallet.id]

    def check_integrity(self) -> int:
        """Écart de stock (doit valoir 0) : entrées moins tout ce qui est physiquement localisé."""
        located = (sum(s.stock for s in self.shelves) + sum(p.units for p in self.pallets.values())
                   + sum(self.withdrawn.values()))
        return self.initial_units + self.inbound_units - located

    def lowest_stock(self, count: int) -> list[int]:
        """SKU à réapprovisionner en priorité : couverture (stock / popularité) la plus faible."""
        def coverage(shelf: Shelf) -> float:
            expected = shelf.available + shelf.incoming
            return expected / (shelf.capacity * (0.15 + 20 * self.catalog[shelf.sku].popularity))

        return [s.sku for s in sorted(self.shelves, key=coverage)[:count]]

    # --- Palettes --------------------------------------------------------------------------------
    def new_pallet(self, sku: int, units: int) -> Pallet:
        """Crée une palette entrante et la compte dans les entrées."""
        pallet = Pallet(next(self._pallet_ids), sku, units)
        self.pallets[pallet.id] = pallet
        self.inbound_units += units
        self.by_sku[sku].incoming += units
        return pallet

    # --- Tâches ----------------------------------------------------------------------------------
    def post_task(self, kind: TaskKind, stops: list[Stop], tick: int, deadline: int, **extra: Any) -> Task:
        """Affiche une nouvelle tâche au tableau."""
        task = Task(next(self._task_ids), kind, stops, tick, deadline, **extra)
        self.tasks[task.id] = task
        return task

    def open_tasks(self) -> list[Task]:
        """Tâches que personne n'a encore prises."""
        return [t for t in self.tasks.values() if t.state is TaskState.OPEN]

    def claim(self, task_id: int, owner: str, tick: int) -> Task | None:
        """Prise d'une tâche : atomique, donc jamais deux propriétaires même si des messages se croisent."""
        task = self.tasks.get(task_id)
        if task is None or task.state is not TaskState.OPEN:
            return None
        task.state, task.owner, task.started = TaskState.ASSIGNED, owner, tick
        task.attempts += 1
        return task

    def reopen(self, task: Task) -> None:
        """Remet une tâche au tableau (annulation, panne)."""
        task.state, task.owner, task.started = TaskState.OPEN, None, None

    def finish(self, task: Task) -> None:
        """Retire une tâche terminée du tableau."""
        task.state = TaskState.DONE
        self.tasks.pop(task.id, None)
