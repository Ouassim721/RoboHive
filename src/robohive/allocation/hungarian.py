"""A2 — Affectation optimale centralisée (algorithme hongrois).

[Cours Architectures — client-serveur] Problème d'affectation : trouver la permutation x minimisant
    Σ_i Σ_j  c_ij · x_ij     avec une tâche au plus par robot et un robot au plus par tâche.
L'algorithme hongrois (Kuhn, 1955 ; Munkres, 1957) donne l'optimum en O(n³). On utilise
`scipy.optimize.linear_sum_assignment`. C'est la référence d'efficacité **à chaque cycle**, au prix d'un
point unique de défaillance : le serveur qui fait le calcul.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment

from robohive.allocation.base import Allocator, RobotBelief
from robohive.orders.orders import Task


class HungarianAllocator(Allocator):
    """Minimise le coût total robots-tâches du cycle."""

    name = "hungarian"

    def assign(self, tasks: list[Task], robots: list[RobotBelief]) -> list[tuple[Task, str]]:
        """Construit la matrice des coûts (distance - bonus d'urgence + pénalité de batterie) et la résout."""
        cfg = self.engine.config.allocation
        # Les tâches trop peu urgentes pour être servies ce cycle sont écartées : la matrice reste petite.
        urgent = sorted(tasks, key=self.engine.urgency, reverse=True)[:2 * len(robots)]
        bonus = np.array([cfg.urgency_weight * self.engine.urgency(t) for t in urgent])
        cost = np.array([[self.distance(r, t) + cfg.battery_weight * max(0.0, 45.0 - r.soc) for t in urgent]
                         for r in robots]) - bonus
        rows, columns = linear_sum_assignment(cost)
        return [(urgent[j], robots[i].name) for i, j in zip(rows, columns, strict=True)]
