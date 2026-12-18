"""A* individuel sur la grille (P0).

[Cours SMA — agents réactifs, sans communication] Chaque robot calcule **seul** son chemin, sans savoir où
vont les autres. C'est la méthode classique, et la source des bouchons que P1 et P2 suppriment.

Algorithme A* (Hart, Nilsson et Raphael, 1968) : on développe toujours le nœud de plus petit
    f(n) = g(n) + h(n)
avec g(n) le coût déjà payé depuis le départ et h(n) une estimation du reste. Si h ne surestime jamais,
le chemin trouvé est optimal. Ici h est la vraie distance hors trafic, donc A* va droit au but.
"""

from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable

from robohive.warehouse.layout import UNREACHABLE, Cell


def astar(start: Cell, goal: Cell, neighbors: Callable[[Cell], Iterable[Cell]], heuristic: dict[Cell, int],
          blocked: set[Cell] | frozenset[Cell] = frozenset()) -> list[Cell] | None:
    """Plus court chemin de `start` à `goal` (départ exclu), ou `None` s'il n'existe pas."""
    if start not in heuristic:
        return None
    frontier = [(heuristic[start], 0, start)]
    cost = {start: 0}
    parent: dict[Cell, Cell] = {}
    while frontier:
        _, g, cell = heapq.heappop(frontier)
        if cell == goal:
            path = []
            while cell != start:
                path.append(cell)
                cell = parent[cell]
            return path[::-1]
        if g > cost[cell]:
            continue  # entrée périmée : un meilleur chemin vers cette case a été trouvé depuis
        for target in neighbors(cell):
            if target in blocked or target not in heuristic:
                continue
            new_cost = g + 1
            if new_cost < cost.get(target, UNREACHABLE):
                cost[target] = new_cost
                parent[target] = cell
                heapq.heappush(frontier, (new_cost + heuristic[target], new_cost, target))
    return None
