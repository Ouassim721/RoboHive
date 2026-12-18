"""A1 — Glouton : chaque tâche, dans l'ordre d'arrivée, va au robot libre le plus proche.

Heuristique classique et rapide, mais « myope » : elle choisit le meilleur robot pour la tâche courante sans
voir qu'il aurait été bien plus utile à la suivante.
"""

from __future__ import annotations

from robohive.allocation.base import Allocator, RobotBelief
from robohive.orders.orders import Task


class NearestAllocator(Allocator):
    """Robot libre le plus proche."""

    name = "nearest"

    def assign(self, tasks: list[Task], robots: list[RobotBelief]) -> list[tuple[Task, str]]:
        """Parcourt les tâches par ancienneté et choisit à chaque fois le robot le plus proche."""
        free, pairs = list(robots), []
        for task in sorted(tasks, key=lambda t: t.id):
            if not free:
                break
            best = min(free, key=lambda r: self.distance(r, task))
            free.remove(best)
            pairs.append((task, best.name))
        return pairs
