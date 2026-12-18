"""Commandes, palettes et tâches : les objets passifs que manipulent les agents.

[Cours SMA — agent vs objet] Une commande ne fait rien d'elle-même : elle change d'état uniquement parce
qu'un agent agit sur elle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from robohive.warehouse.layout import Cell


class OrderStatus(str, Enum):
    """Étapes d'une commande, affichées telles quelles dans le flux des commandes."""

    WAITING_STOCK = "attente_stock"
    RECEIVED = "recue"
    ASSIGNED = "attribuee"
    PICKED = "prelevee"
    PACKED = "emballee"
    LOADED = "chargee"
    SHIPPED = "expediee"


PRIORITY_WEIGHT = {"standard": 1.0, "premium": 1.6, "express": 2.5}


@dataclass
class Order:
    """Commande client. `deadline` est l'heure de départ (en pas) du camion visé."""

    id: int
    created: int
    lines: dict[int, int]
    priority: str
    carrier: int
    deadline: int
    status: OrderStatus = OrderStatus.RECEIVED
    robot: str | None = None
    station: int | None = None
    shipped_at: int | None = None
    late: bool = False
    picking_error: bool = False
    history: list[tuple[int, str]] = field(default_factory=list)

    @property
    def units(self) -> int:
        """Nombre total d'articles."""
        return sum(self.lines.values())

    def set_status(self, status: OrderStatus, tick: int) -> None:
        """Change l'état et garde la trace datée."""
        self.status = status
        self.history.append((tick, status.value))


@dataclass
class Pallet:
    """Palette d'un seul SKU. `label` est la catégorie lue ou prédite à la réception."""

    id: int
    sku: int
    units: int
    cell: Cell | None = None
    sample: int | None = None
    predicted_class: int | None = None
    confidence: float = 1.0
    target_sku: int | None = None
    checked: bool = False


class TaskKind(str, Enum):
    """Types de missions confiées aux robots ou aux humains."""

    UNLOAD = "decharger"
    PUTAWAY = "ranger"
    REPLENISH = "reapprovisionner"
    PICK = "prelever"
    LOAD = "charger"


TASK_LABELS = {TaskKind.UNLOAD: "décharger", TaskKind.PUTAWAY: "ranger", TaskKind.REPLENISH: "réapprovisionner",
               TaskKind.PICK: "prélever", TaskKind.LOAD: "charger"}


class TaskState(str, Enum):
    """Cycle de vie d'une tâche."""

    OPEN = "ouverte"
    ASSIGNED = "attribuee"
    DONE = "terminee"


@dataclass
class Stop:
    """Étape d'une tâche : aller en `cell`, y travailler `duration` pas, puis appliquer `action`."""

    cell: Cell
    action: str
    duration: int
    sku: int | None = None
    units: int = 0
    ref: int | None = None


@dataclass
class Task:
    """Mission complète : une suite d'étapes exécutée par un seul transporteur."""

    id: int
    kind: TaskKind
    stops: list[Stop]
    created: int
    deadline: int
    priority: float = 1.0
    orders: list[int] = field(default_factory=list)
    pallet: int | None = None
    state: TaskState = TaskState.OPEN
    owner: str | None = None
    started: int | None = None
    attempts: int = 0
    truck: int | None = None

    @property
    def first_cell(self) -> Cell:
        """Premier lieu à rejoindre."""
        return self.stops[0].cell

    def label(self) -> str:
        """Nom court affiché dans l'interface."""
        if self.orders:
            return f"{TASK_LABELS[self.kind]} #{', #'.join(str(o) for o in self.orders[:3])}"
        return f"{TASK_LABELS[self.kind]} palette {self.pallet}"
