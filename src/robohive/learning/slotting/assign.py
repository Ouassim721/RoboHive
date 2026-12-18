"""Affectation des produits aux étagères, ou « slotting » (F9).

- `random` : produits placés au hasard dans leur catégorie (situation de départ) ;
- `abc` : les plus vendus au plus près de l'emballage (analyse ABC / Pareto) ;
- `abc_assoc` : ABC, puis rapprochement des produits souvent achetés ensemble (règles d'association).
"""

from __future__ import annotations

import numpy as np

from robohive.learning.slotting.store import load_rules
from robohive.orders.catalog import Catalog
from robohive.warehouse.layout import Layout


def shelf_costs(layout: Layout) -> np.ndarray:
    """Distance de chaque étagère à son poste d'emballage le plus proche."""
    entries = layout.cells["P"]
    return np.array([min(layout.distance(s.access, p) for p in entries) for s in layout.shelves], dtype=float)


def assign_skus(method: str, layout: Layout, catalog: Catalog, rng: np.random.Generator) -> list[int]:
    """Renvoie le SKU placé dans chaque étagère ; un produit reste toujours dans sa catégorie."""
    costs = shelf_costs(layout)
    result = [-1] * len(layout.shelves)
    for category in sorted({s.category for s in layout.shelves}):
        places = [i for i, s in enumerate(layout.shelves) if s.category == category]
        skus = [s.id for s in catalog.skus if s.category == category]
        if method == "random":
            skus = [int(s) for s in rng.permutation(skus)]
        else:
            places.sort(key=lambda i: costs[i])
            skus.sort(key=lambda s: -catalog[s].popularity)
        for place, sku in zip(places, skus, strict=True):
            result[place] = sku
    return _bring_companions_closer(result, layout, catalog, costs) if method == "abc_assoc" else result


def _bring_companions_closer(assignment: list[int], layout: Layout, catalog: Catalog, costs: np.ndarray
                             ) -> list[int]:
    """Recherche locale : échange deux produits si cela rapproche des articles achetés ensemble.

    Gain d'un échange = baisse de  Σ popularité × distance à l'emballage + Σ poids(règle) × distance(i, j).
    On n'accepte que les gains stricts : le résultat n'est jamais pire que le rangement ABC.
    """
    rules = load_rules(len(catalog))
    if not rules:
        return assignment
    place_of = {sku: i for i, sku in enumerate(assignment)}
    links: dict[int, list[tuple[int, float]]] = {}
    for a, b, weight in rules:
        links.setdefault(a, []).append((b, weight))
        links.setdefault(b, []).append((a, weight))
    cells = [s.access for s in layout.shelves]

    def cost(sku: int) -> float:
        """Coût logistique d'un produit à sa place actuelle."""
        x, y = cells[place_of[sku]]
        near = sum(w * (abs(x - cells[place_of[o]][0]) + abs(y - cells[place_of[o]][1]))
                   for o, w in links.get(sku, []))
        return catalog[sku].popularity * costs[place_of[sku]] + near

    def swap(a: int, b: int) -> None:
        place_of[a], place_of[b] = place_of[b], place_of[a]

    for _ in range(2):
        for sku in sorted(links, key=lambda s: -catalog[s].popularity):
            for other in [s.id for s in catalog.skus if s.category == catalog[sku].category and s.id != sku]:
                before = cost(sku) + cost(other)
                swap(sku, other)
                if cost(sku) + cost(other) >= before - 1e-12:
                    swap(sku, other)
    for sku, place in place_of.items():
        assignment[place] = sku
    return assignment
