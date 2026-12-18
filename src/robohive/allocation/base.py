"""Interface commune des stratégies d'allocation (patron Stratégie, F5).

Toutes les stratégies répondent à la même question : « qui fait quoi ? ». Les stratégies **centralisées**
(A0, A1, A2, A5) implémentent `assign` et sont appelées par le superviseur. Les stratégies **distribuées**
(A3, A4) implémentent `step` et `handle` : l'affectation émerge des messages échangés.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from robohive.communication.acl import ACLMessage
from robohive.orders.orders import Task
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


@dataclass
class RobotBelief:
    """Ce que le superviseur croit savoir d'un robot, d'après son dernier message."""

    name: str
    cell: Cell
    soc: float
    free: bool
    seen: int


class Allocator:
    """Stratégie d'allocation. Les valeurs par défaut correspondent à une stratégie centralisée."""

    name = "base"
    centralized = True
    allows_queue = False  # un robot occupé peut-il accepter une tâche d'avance ?

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine

    def assign(self, tasks: list[Task], robots: list[RobotBelief]) -> list[tuple[Task, str]]:
        """Associe des tâches à des robots libres (stratégies centralisées)."""
        return []

    def step(self) -> None:
        """Fait avancer un protocole distribué (rien à faire pour une stratégie centralisée)."""

    def handle(self, message: ACLMessage) -> None:
        """Traite une réponse reçue par l'initiateur (stratégies distribuées)."""

    def distance(self, robot: RobotBelief, task: Task) -> int:
        """Distance entre un robot et le début d'une tâche."""
        return self.engine.layout.distance(robot.cell, task.first_cell)
