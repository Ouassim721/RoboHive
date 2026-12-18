"""Lecture des règles d'association enregistrées dans `models/`."""

from __future__ import annotations

import json
from functools import lru_cache

from robohive.core.config import ROOT

RULES_PATH = ROOT / "models" / "association_rules.json"


@lru_cache(maxsize=8)
def load_rules(n_skus: int) -> list[tuple[int, int, float]]:
    """Règles « achetés ensemble » (produit, produit, poids) valables pour ce catalogue."""
    if not RULES_PATH.exists():
        return []
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))["rules"]
    return [(r["a"], r["b"], r["weight"]) for r in data if r["a"] < n_skus and r["b"] < n_skus]
