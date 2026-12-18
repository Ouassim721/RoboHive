"""Étagère : l'exemple type d'**objet passif** du système.

[Cours SMA — agents vs objets] « Si personne n'active une méthode de l'objet, il ne se passe rien. »
Une étagère ne décide rien et ne communique pas ; un robot, lui, prend des initiatives.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from robohive.warehouse.layout import ShelfSpot


@dataclass
class Shelf:
    """Emplacement de stockage d'un SKU.

    `stock` : unités comptées par le WMS. `reserved` : unités promises à des commandes.
    `misplaced` : parmi `stock`, unités qui sont en réalité un autre SKU {sku réel: unités}.
    """

    spot: ShelfSpot
    sku: int
    capacity: int
    stock: int = 0
    reserved: int = 0
    incoming: int = 0
    misplaced: dict[int, int] = field(default_factory=dict)

    @property
    def available(self) -> int:
        """Unités encore disponibles pour de nouvelles commandes."""
        return self.stock - self.reserved

    @property
    def fill(self) -> float:
        """Taux de remplissage entre 0 et 1 (jauge de l'interface)."""
        return min(1.0, self.stock / self.capacity)
