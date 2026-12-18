"""A4 — Enchères séquentielles avec regroupement (batch picking).

Avant d'ouvrir les enchères, l'initiateur réunit des commandes dont les étagères sont proches : un seul
trajet sert alors plusieurs clients. Critère d'ajout d'une commande c à un lot L :
    détour(L, c) = longueur(L ∪ {c}) - longueur(L) <= détour maximal
tant que la capacité du robot (articles et bacs) n'est pas dépassée.
"""

from __future__ import annotations

from robohive.allocation.cnp import ContractNetAllocator
from robohive.orders.orders import Stop, Task, TaskKind

MAX_CANDIDATES = 36  # commandes examinées par pas : au-delà, elles ne seraient pas servies tout de suite


class BatchAuctionAllocator(ContractNetAllocator):
    """Contract Net portant sur des lots de commandes."""

    name = "batch_auction"

    def step(self) -> None:
        """Regroupe les commandes en attente, puis délègue au Contract Net."""
        self._build_batches()
        super().step()

    def _length(self, stops: list[Stop]) -> int:
        """Longueur d'une tournée, en cases."""
        layout = self.engine.layout
        return sum(layout.distance(a.cell, b.cell) for a, b in zip(stops, stops[1:], strict=False))

    def _build_batches(self) -> None:
        """Complète les commandes les plus urgentes avec des voisines compatibles."""
        engine, fleet = self.engine, self.engine.config.fleet
        auctioned = {a.task_id for a in self.protocol.auctions.values()}
        picks = [t for t in engine.inventory.open_tasks()
                 if t.kind is TaskKind.PICK and t.id not in auctioned and len(t.orders) < fleet.capacity_orders]
        idle = sum(r.available and r.task is None and not r.queue for r in engine.robots.values())
        if len(picks) <= max(1, idle):
            return  # assez de bras : regrouper retarderait les clients sans rien gagner
        picks = sorted(picks, key=engine.urgency, reverse=True)[:MAX_CANDIDATES]
        used: set[int] = set()
        for base in picks[:engine.config.allocation.max_parallel_cfp]:
            if base.id in used:
                continue
            for other in picks:
                if other.id in used or other is base or len(base.orders) + len(other.orders) > fleet.capacity_orders:
                    continue
                if self._try_merge(base, other):
                    used.add(other.id)
            used.add(base.id)

    def _try_merge(self, base: Task, other: Task) -> bool:
        """Fusionne `other` dans `base` si le détour est faible et la capacité suffisante."""
        engine = self.engine
        picks = [s for s in base.stops + other.stops if s.action == "pick"]
        if sum(s.units for s in picks) > engine.config.fleet.capacity_units:
            return False
        final = base.stops[-1]
        merged = [*engine.route_stops(picks, final.cell), final]
        if self._length(merged) - self._length(base.stops) > engine.config.allocation.batch_max_detour:
            return False
        stations = engine.packing_stations
        if other.stops[-1].ref != final.ref:
            stations[other.stops[-1].ref].planned -= 1
            stations[final.ref].planned += 1
        base.stops, base.orders = merged, base.orders + other.orders
        base.priority, base.deadline = max(base.priority, other.priority), min(base.deadline, other.deadline)
        engine.inventory.tasks.pop(other.id)
        engine.metrics.count("commandes_regroupees")
        return True
