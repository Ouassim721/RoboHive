"""Déplacement piéton partagé par les préparateurs et les techniciens.

Une personne descend la carte des distances vers son but. Elle n'entre jamais sur la case d'un robot **en
mouvement**, mais peut longer un robot à l'arrêt : une case mesure 5 m, et les robots restent figés à son
approche (`safety/`). Sans cette règle, un technicien et une file de robots se bloquaient mutuellement dans
une allée étroite : les robots attendaient la réparation, le technicien attendait qu'ils partent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.agents.humans.body import HumanBody
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


def walk_toward(agent, body: HumanBody, goal: Cell, engine: WarehouseEngine, stop_before: bool = False) -> bool:
    """Avance d'au plus une case vers `goal`. Renvoie vrai si l'agent est arrivé.

    `stop_before` : s'arrêter sur une case voisine (un technicien ne monte pas sur le robot en panne).
    """
    distances = engine.layout.walk_distances_to(goal)
    here = distances.get(agent.pos)
    if here is None or here <= (1 if stop_before else 0):
        return True
    cargo = getattr(agent, "cargo", None)
    if not body.advance(loaded=cargo is not None and cargo.loaded):
        return False
    robots = {r.pos for r in engine.robots.values() if r.moved} | engine.traffic.spills
    options = [c for c in engine.layout.walk_neighbors(agent.pos) if c not in robots]
    closer = [c for c in options if distances.get(c, here) < here]
    sideways = [c for c in options if distances.get(c, here + 2) <= here + 1]
    if closer:
        engine.grid.move_agent(agent, closer[0])
    elif sideways and engine.rng.random() < 0.5:
        engine.grid.move_agent(agent, sideways[int(engine.rng.integers(len(sideways)))])  # contourner un robot
    else:
        return False
    body.walked_one_cell()
    return distances[agent.pos] <= (1 if stop_before else 0)
