"""Agent d'inventaire (WMS) : gardien du tableau noir.

[Cours SMA — QUERY(A, B)[P] : « sais-tu si... ? » ; B répond par INFORM]
Le gestionnaire de commandes lui demande si une commande est réalisable (`QUERY_IF`). Il réserve le stock
et répond (`INFORM`). La réservation est mémorisée : si la réponse se perd, la question peut être reposée
sans réserver deux fois.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.communication.acl import Performative

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class InventoryAgent(mesa.Agent):
    """Répond aux questions sur le stock et réserve les articles."""

    name = "inventaire"

    def __init__(self, model: WarehouseEngine) -> None:
        super().__init__(model)
        self.reserved: set[int] = set()

    def step(self) -> None:
        """Répond à toutes les questions reçues."""
        for message in self.model.bus.receive(self.name):
            if message.performative is not Performative.QUERY_IF:
                continue
            order_id = message.content["commande"]
            inventory = self.model.inventory
            if order_id not in self.reserved and inventory.try_reserve(inventory.orders[order_id]):
                self.reserved.add(order_id)
            self.model.send_reply(message, Performative.INFORM, commande=order_id, disponible=order_id in self.reserved)
