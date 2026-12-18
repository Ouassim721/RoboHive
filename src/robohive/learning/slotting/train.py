"""Extrait les règles d'association et mesure l'effet théorique de chaque rangement (F9).

Sorties : `models/association_rules.json` et `experiments/results/slotting.json`.
Usage : python -m robohive.learning.slotting.train
"""

from __future__ import annotations

import json
import sys

import numpy as np

from robohive.core.config import ROOT, load_config
from robohive.learning.slotting.assign import assign_skus, shelf_costs
from robohive.learning.slotting.association_rules import basket_table, mine_rules
from robohive.learning.slotting.store import RULES_PATH, load_rules
from robohive.orders.catalog import build_catalog
from robohive.orders.generator import OrderGenerator
from robohive.warehouse.layout import load_layout


def theoretical_distances(method: str, orders: list[dict[int, int]]) -> dict[str, float]:
    """Distances moyennes pour un échantillon de commandes : jusqu'à l'emballage, et entre articles d'un panier."""
    layout = load_layout(load_config("journee_type").layout)
    catalog = build_catalog(tuple(s.category for s in layout.shelves))
    assignment = assign_skus(method, layout, catalog, np.random.default_rng(1))
    place = {sku: i for i, sku in enumerate(assignment)}
    costs = shelf_costs(layout)
    cells = [s.access for s in layout.shelves]
    to_pack = [np.mean([costs[place[s]] for s in order]) for order in orders]
    spread = [np.mean([abs(cells[place[a]][0] - cells[place[b]][0]) + abs(cells[place[a]][1] - cells[place[b]][1])
                       for a in order for b in order if a < b]) for order in orders if len(order) > 1]
    return {"cases_jusqu_a_l_emballage": round(float(np.mean(to_pack)), 2),
            "cases_entre_articles_d_un_panier": round(float(np.mean(spread)), 2)}


def main() -> None:
    """Extrait, enregistre, compare."""
    sys.stdout.reconfigure(encoding="utf-8")
    table = basket_table()
    rules = mine_rules(table)
    # Même unité que la popularité du catalogue (part des lignes de commande), pour que le compromis entre
    # « près de l'emballage » et « près de son compagnon » se fasse à échelle égale.
    lines = float(table.mean().sum())
    data = [{"a": int(r.a), "b": int(r.b), "weight": round(float(r.support) / lines, 6),
             "lift": round(float(r.lift), 2), "confidence": round(float(r.confidence), 3),
             "support": round(float(r.support), 5)}
            for r in rules.itertuples()]
    RULES_PATH.write_text(json.dumps({"source": "Online Retail II (UCI), FP-Growth", "paniers": len(table),
                                      "rules": data}), encoding="utf-8")
    load_rules.cache_clear()
    config = load_config("journee_type")
    layout = load_layout(config.layout)
    catalog = build_catalog(tuple(s.category for s in layout.shelves))
    rng = np.random.default_rng(99)
    generator = OrderGenerator(config, catalog, 4)
    orders = [generator.basket(rng) for _ in range(5000)]
    report = {"paniers": len(table), "regles": len(data), "lift_median": round(float(rules["lift"].median()), 2),
              "rangements": {m: theoretical_distances(m, orders) for m in ("random", "abc", "abc_assoc")}}
    (ROOT / "experiments" / "results" / "slotting.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
