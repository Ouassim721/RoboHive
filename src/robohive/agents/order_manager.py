"""Gestionnaire de commandes : reçoit les commandes, crée les tâches, initie le Contract Net.

[Cours SMA — agent cognitif ; protocoles de coopération : décomposer puis répartir les tâches]

Ce **rôle** est normalement tenu par le serveur de l'entrepôt. S'il tombe en panne en mode Contract Net,
les robots s'en aperçoivent (plus de signe de vie au tableau noir) et élisent l'un d'eux, qui reprend le
rôle : il n'y a donc pas de point unique de défaillance. En mode centralisé, rien ne remplace le superviseur.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.communication.acl import Performative
from robohive.orders.orders import PRIORITY_WEIGHT, Order, OrderStatus, Stop, TaskKind

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine

ASK_AGAIN = 12     # pas avant de reposer une question de stock restée sans réponse
RETRY_STOCK = 60   # pas avant de redemander un produit en rupture
MAX_QUERIES = 12   # questions de stock envoyées par pas


class OrderManagerAgent(mesa.Agent):
    """Transforme les commandes reçues en tâches de prélèvement."""

    name = "commandes"

    def __init__(self, model: WarehouseEngine) -> None:
        super().__init__(model)
        self.pending: dict[int, int] = {}  # commande -> instant à partir duquel (re)demander le stock

    def receive_order(self, order: Order) -> None:
        """Dépose une nouvelle commande dans la file d'entrée."""
        self.pending[order.id] = self.model.tick

    def step(self) -> None:
        """Traite ses messages puis avance les commandes en attente de stock."""
        identity = self.model.initiator
        self.model.heartbeat = self.model.tick  # signe de vie lu par les robots
        for message in self.model.bus.receive(identity):
            if message.sender == "inventaire":
                self._on_stock_answer(message.content)
            else:
                self.model.allocator.handle(message)
        due = [o for o, t in self.pending.items() if t <= self.model.tick][:MAX_QUERIES]
        for order_id in due:
            self.pending[order_id] = self.model.tick + ASK_AGAIN
            self.model.send(Performative.QUERY_IF, identity, "inventaire", {"commande": order_id}, ontology="stock")

    def _on_stock_answer(self, content: dict) -> None:
        """Stock réservé : on crée la tâche. Rupture : on attendra le réapprovisionnement."""
        order_id = content["commande"]
        if order_id not in self.pending:
            return  # réponse en double
        order = self.model.inventory.orders[order_id]
        if content["disponible"]:
            del self.pending[order_id]
            if order.status is OrderStatus.WAITING_STOCK:
                order.set_status(OrderStatus.RECEIVED, self.model.tick)
            self._post_pick(order)
        else:
            if order.status is not OrderStatus.WAITING_STOCK:
                order.set_status(OrderStatus.WAITING_STOCK, self.model.tick)
                self.model.metrics.count("ruptures")
            self.pending[order_id] = self.model.tick + RETRY_STOCK

    def _post_pick(self, order: Order) -> None:
        """Crée la tâche de prélèvement : étagères dans un ordre court, puis le poste le moins chargé."""
        model = self.model
        station = min(model.packing_stations, key=lambda s: (s.load, s.index))
        station.planned += 1
        picks = [Stop(model.inventory.by_sku[sku].spot.access, "pick", model.config.work.lift, sku, units, order.id)
                 for sku, units in order.lines.items()]
        stops = model.route_stops(picks, station.entry)
        stops.append(Stop(station.entry, "pack", model.config.work.drop, ref=station.index))
        model.inventory.post_task(TaskKind.PICK, stops, model.tick, order.deadline,
                                  priority=PRIORITY_WEIGHT[order.priority], orders=[order.id])
