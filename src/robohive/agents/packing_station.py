"""Poste de préparation et d'emballage (F1, F12).

En mode hybride et manuel, un opérateur humain prélève dans le bac et emballe sans marcher
(goods-to-person). En mode robotisé, une machine emballe, plus lentement (hypothèse de simulation).
"""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

import mesa

from robohive.orders.orders import OrderStatus
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.agents.carrier import Carrier
    from robohive.agents.humans.station_operator import StationOperatorAgent
    from robohive.core.engine import WarehouseEngine


class PackingStation(mesa.Agent):
    """File d'attente de commandes à emballer, avec une entrée et une sortie."""

    def __init__(self, model: WarehouseEngine, index: int, entry: Cell, seat: Cell, exit_cell: Cell) -> None:
        super().__init__(model)
        self.name = f"E{index + 1}"
        self.index, self.entry, self.seat, self.exit = index, entry, seat, exit_cell
        self.waiting: deque[int] = deque()
        self.output: list[int] = []
        self.current: int | None = None
        self.work_left = 0.0
        self.operator: StationOperatorAgent | None = None
        self.planned = 0  # commandes déjà promises à ce poste mais pas encore arrivées

    @property
    def load(self) -> int:
        """Charge du poste, utilisée pour répartir les commandes."""
        return len(self.waiting) + self.planned + (self.current is not None)

    def receive(self, order_id: int, picked_by: Carrier) -> None:
        """Reçoit une commande prélevée."""
        order = self.model.inventory.orders[order_id]
        order.station = self.index
        self.planned = max(0, self.planned - 1)
        self.waiting.append(order_id)
        picked_by_error = getattr(picked_by, "error_rate", 0.0)
        if self.model.rng.random() < picked_by_error * len(order.lines):
            order.picking_error = True

    def step(self) -> None:
        """Emballe : une commande à la fois, à la vitesse de l'opérateur (ou de la machine)."""
        work = self.model.config.work
        speed = self.operator.speed if self.operator else 1.0
        if self.current is None and self.waiting and speed > 0:
            self.current = self.waiting.popleft()
            lines = len(self.model.inventory.orders[self.current].lines)
            base = work.pack_human if self.operator else work.pack_auto
            self.work_left = base + (lines - 1)
        if self.current is None or speed <= 0:
            return
        self.work_left -= speed
        if self.operator:
            self.operator.worked()
        if self.work_left <= 0:
            self._finish()

    def _finish(self) -> None:
        """Colis terminé : il attend en sortie qu'un robot l'emporte au quai."""
        order = self.model.inventory.orders[self.current]
        if self.operator and self.model.rng.random() < self.operator.error_rate:
            order.picking_error = True
        order.set_status(OrderStatus.PACKED, self.model.tick)
        if order.picking_error:
            self.model.metrics.count("erreurs_preparation")
        self.output.append(order.id)
        self.model.metrics.packed(self.model.tick)
        self.current = None
