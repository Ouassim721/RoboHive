"""Couche de sécurité non contournable (F11, §11.2).

[Cours SMA — agent hybride : la couche **réactive** prime sur la couche cognitive] Quels que soient le plan,
la stratégie ou l'urgence d'une commande, tout déplacement passe par ces deux filtres :

1. `filter_humans` : s'arrêter si un humain est trop proche, ralentir dans son halo ;
2. `arbitrate` : deux robots n'occupent jamais la même case et ne se croisent jamais « à travers ».

Aucun autre module ne déplace un robot : la règle est donc réellement incontournable, et elle est testée.
"""

from __future__ import annotations

from collections.abc import Iterable

from robohive.warehouse.layout import Cell


def chebyshev(a: Cell, b: Cell) -> int:
    """Distance en « carré » : 1 pour les huit cases voisines."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class SafetyLayer:
    """Filtre les déplacements souhaités avant de les autoriser."""

    def __init__(self, halo_stop: int, halo_slow: int) -> None:
        """`halo_stop` : distance interdite ; `halo_slow` : distance où la vitesse est divisée par deux."""
        self.halo_stop, self.halo_slow = halo_stop, halo_slow
        self.emergency_stop = False

    def filter_humans(self, position: Cell, target: Cell, humans: Iterable[Cell], tick: int) -> tuple[Cell, str]:
        """Case réellement autorisée et motif (`""`, `"stop"` ou `"slow"`).

        S'éloigner d'un humain voisin reste permis : un robot figé contre une personne serait un piège. Mais
        tant qu'une personne longe le robot (même case), il ne démarre sous aucun prétexte.
        """
        if self.emergency_stop:
            return position, "stop"
        if target == position:
            return position, ""
        slow = False
        for human in humans:
            after, before = chebyshev(target, human), chebyshev(position, human)
            if before == 0 or (after <= self.halo_stop and after <= before):
                return position, "stop"
            slow = slow or after <= self.halo_slow
        return (position, "slow") if slow and tick % 2 else (target, "slow" if slow else "")

    @staticmethod
    def arbitrate(positions: dict[str, Cell], desired: dict[str, Cell], rank: dict[str, float]
                  ) -> tuple[dict[str, Cell], dict[str, str]]:
        """Rend les déplacements compatibles entre eux.

        On part de tous les souhaits et on refuse, jusqu'à stabilité, tout mouvement qui mènerait sur une
        case conservée par un autre robot, disputée par un robot mieux classé, ou en échange frontal.
        Chaque tour refuse au moins un mouvement : la boucle se termine toujours.

        Renvoie les cases finales et, pour chaque robot refusé, celui qui l'a bloqué.
        """
        final = dict(desired)
        occupant = {cell: robot for robot, cell in positions.items()}
        blocked: dict[str, str] = {}
        changed = True
        while changed:
            changed = False
            claims: dict[Cell, str] = {}
            # Un robot qui reste sur place est toujours prioritaire sur sa propre case.
            for robot in sorted(final, key=lambda r: (final[r] != positions[r], -rank.get(r, 0.0), r)):
                target = final[robot]
                if target == positions[robot]:
                    claims[target] = robot
                    continue
                rival = claims.get(target)
                if rival is None:
                    other = occupant.get(target)
                    if other is not None and other != robot and final.get(other) == positions[robot]:
                        rival = other  # échange de cases : choc frontal
                if rival is not None:
                    final[robot] = positions[robot]
                    blocked[robot] = rival
                    changed = True
                    break  # les revendications ont changé : on recommence proprement
                claims[target] = robot
        return final, blocked


def count_collisions(before: dict[str, Cell], after: dict[str, Cell]) -> int:
    """Contrôle indépendant, après coup : cases partagées et croisements frontaux (doit valoir 0)."""
    shared = len(after) - len(set(after.values()))
    moved = {robot: (before[robot], cell) for robot, cell in after.items()
             if robot in before and before[robot] != cell}
    edges = set(moved.values())
    swaps = sum((b, a) in edges for a, b in edges) // 2
    return shared + swaps
