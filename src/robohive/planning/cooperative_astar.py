"""A* coopératif à fenêtre glissante, WHCA* (P1).

[Cours SMA — coordination par partage de ressources] Référence : D. Silver, « Cooperative Pathfinding »,
AIIDE 2005. On cherche un chemin non plus dans l'espace (x, y) mais dans l'**espace-temps** (x, y, t) :
attendre sur place devient un mouvement comme un autre. Les cases réservées par les autres robots sont
interdites à l'instant où ils y seront.

Trois idées à retenir :
1. fenêtre : on ne planifie que les W prochains pas, car l'avenir lointain changera de toute façon ;
2. au-delà de la fenêtre, l'heuristique (vraie distance hors trafic) estime la fin du trajet ;
3. les robots planifient l'un après l'autre, les plus prioritaires d'abord.
"""

from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable

from robohive.planning.reservation_table import ReservationTable
from robohive.warehouse.layout import Cell


def cooperative_path(robot: str, start: Cell, goal: Cell, tick: int, *, window: int, step: int,
                     neighbors: Callable[[Cell], Iterable[Cell]], heuristic: dict[Cell, int],
                     table: ReservationTable, forbidden: Callable[[Cell, int], bool]) -> list[Cell] | None:
    """Trajet sans conflit sur la fenêtre, sous la forme d'une case par pas.

    Paramètres : `step` durée d'un déplacement (1 à vide, 2 chargé) ; `forbidden(case, instant)` obstacles
    temporaires (robots immobiles, humains). Le résultat commence par `start` (instant `tick`) et contient
    `window + 1` cases. `None` si aucun trajet n'existe, même en attendant.
    """
    if start not in heuristic:
        return None
    end = tick + window

    def open_at(cell: Cell, t: int) -> bool:
        """La case est-elle utilisable par ce robot à l'instant t ?"""
        return table.is_free(cell, t, robot) and not forbidden(cell, t)

    # f = temps écoulé + temps restant estimé ; à f égal, on préfère le nœud le plus avancé (-t).
    frontier: list[tuple[int, int, Cell]] = [(step * heuristic[start], -tick, start)]
    parent: dict[tuple[Cell, int], tuple[Cell, int]] = {}
    seen = {(start, tick)}
    while frontier:
        _, negative, cell = heapq.heappop(frontier)
        t = -negative
        arrived = cell == goal and all(open_at(goal, u) for u in range(t + 1, end + 1))
        if t >= end or arrived:
            return _rebuild(parent, cell, t, start, tick, end)
        # Attendre un pas sur place.
        if open_at(cell, t + 1) and (cell, t + 1) not in seen:
            seen.add((cell, t + 1))
            parent[(cell, t + 1)] = (cell, t)
            heapq.heappush(frontier, (t + 1 - tick + step * heuristic[cell], -(t + 1), cell))
        # Avancer : un robot chargé reste (step - 1) pas sur sa case avant de passer à la suivante.
        arrival = t + step
        if any(not open_at(cell, u) for u in range(t + 1, arrival)):
            continue
        for target in neighbors(cell):
            if (target, arrival) in seen or target not in heuristic:
                continue
            if not open_at(target, arrival) or table.swap_conflict(cell, target, arrival - 1, robot):
                continue
            seen.add((target, arrival))
            parent[(target, arrival)] = (cell, t)
            heapq.heappush(frontier, (arrival - tick + step * heuristic[target], -arrival, target))
    return None


def _rebuild(parent: dict, cell: Cell, t: int, start: Cell, tick: int, end: int) -> list[Cell]:
    """Remonte les parents et remplit les attentes pour obtenir exactement une case par pas."""
    nodes = [(cell, t)]
    while nodes[-1] != (start, tick):
        nodes.append(parent[nodes[-1]])
    nodes.reverse()
    path: list[Cell] = []
    for (here, t0), (_, t1) in zip(nodes, nodes[1:], strict=False):
        path.extend([here] * (t1 - t0))
    path.extend([cell] * (max(end, t) - t + 1))
    return path
