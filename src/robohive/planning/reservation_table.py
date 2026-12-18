"""Table de réservations espace-temps (P1).

[Cours SMA — interaction indirecte : Blackboard / partage de ressources] Les robots ne se parlent pas pour
se croiser : chacun **écrit** dans une table commune les cases qu'il occupera et à quel instant, et **lit**
celles des autres. La ressource partagée (une case à un instant) sert de médiateur.
"""

from __future__ import annotations

from collections import defaultdict

from robohive.warehouse.layout import Cell


class ReservationTable:
    """Associe (case, instant) à l'unique robot qui l'a réservée."""

    def __init__(self) -> None:
        self.slots: dict[tuple[Cell, int], str] = {}
        self.owned: dict[str, list[tuple[Cell, int]]] = defaultdict(list)

    def owner(self, cell: Cell, tick: int) -> str | None:
        """Robot ayant réservé cette case à cet instant, s'il y en a un."""
        return self.slots.get((cell, tick))

    def is_free(self, cell: Cell, tick: int, robot: str) -> bool:
        """Vrai si la case est libre (ou déjà réservée par ce même robot)."""
        return self.slots.get((cell, tick), robot) == robot

    def swap_conflict(self, origin: Cell, target: Cell, tick: int, robot: str) -> bool:
        """Vrai si un autre robot fait le trajet inverse entre `tick` et `tick + 1` (choc frontal)."""
        other = self.slots.get((target, tick))
        return other is not None and other != robot and self.slots.get((origin, tick + 1)) == other

    def reserve(self, robot: str, path: list[Cell], start: int) -> None:
        """Réserve un trajet : `path[i]` est occupée à l'instant `start + i`."""
        for i, cell in enumerate(path):
            key = (cell, start + i)
            self.slots[key] = robot
            self.owned[robot].append(key)

    def force(self, robot: str, cell: Cell, start: int, length: int) -> set[str]:
        """Réserve d'autorité la case où un robot est immobilisé. Renvoie les robots qui en pâtissent."""
        victims = set()
        for tick in range(start, start + length):
            previous = self.slots.get((cell, tick))
            if previous is not None and previous != robot:
                victims.add(previous)
            self.slots[(cell, tick)] = robot
            self.owned[robot].append((cell, tick))
        return victims

    def release(self, robot: str) -> None:
        """Libère toutes les réservations d'un robot (avant de replanifier)."""
        for key in self.owned.pop(robot, []):
            if self.slots.get(key) == robot:
                del self.slots[key]

    def prune(self, tick: int) -> None:
        """Oublie le passé pour que la table reste petite."""
        self.slots = {key: robot for key, robot in self.slots.items() if key[1] >= tick}
        self.owned = defaultdict(list, {robot: [k for k in keys if k[1] >= tick]
                                        for robot, keys in self.owned.items()})

    def upcoming(self, tick: int) -> list[tuple[Cell, int, str]]:
        """Réservations futures, pour les dessiner en transparence dans l'interface."""
        return [(cell, t, robot) for (cell, t), robot in self.slots.items() if t > tick]
