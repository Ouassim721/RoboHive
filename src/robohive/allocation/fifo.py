"""A0 — FIFO : la plus ancienne tâche va à un robot libre pris au hasard (baseline naïve)."""

from __future__ import annotations

from robohive.allocation.base import Allocator, RobotBelief
from robohive.orders.orders import Task


class FifoAllocator(Allocator):
    """Premier arrivé, premier servi : ni distance, ni urgence, ni batterie."""

    name = "fifo"

    def assign(self, tasks: list[Task], robots: list[RobotBelief]) -> list[tuple[Task, str]]:
        """Associe dans l'ordre d'arrivée, robots mélangés."""
        order = self.engine.rng.permutation(len(robots))
        oldest = sorted(tasks, key=lambda t: t.id)
        return [(task, robots[i].name) for task, i in zip(oldest, order, strict=False)]
