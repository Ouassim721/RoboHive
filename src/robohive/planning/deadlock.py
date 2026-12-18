"""Détection des interblocages par graphe d'attente.

[Cours SMA — éviter le « comportement chaotique » et garder la cohérence] Un interblocage est un **cycle
d'attente** : A attend que B bouge, B attend C, C attend A. Personne ne bougera jamais sans intervention.
Chaque robot n'attend qu'un seul autre robot : il suffit donc de suivre les flèches.
"""

from __future__ import annotations


def find_cycles(waiting_for: dict[str, str]) -> list[frozenset[str]]:
    """Cycles du graphe « robot -> robot qui le bloque ». Chaque cycle est renvoyé une fois."""
    cycles: set[frozenset[str]] = set()
    finished: set[str] = set()
    for origin in waiting_for:
        trail: list[str] = []
        node: str | None = origin
        while node is not None and node not in finished and node not in trail:
            trail.append(node)
            node = waiting_for.get(node)
        if node in trail:
            cycles.add(frozenset(trail[trail.index(node):]))
        finished.update(trail)
    return list(cycles)
