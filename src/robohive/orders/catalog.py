"""Catalogue de produits (SKU) : catégorie, poids, popularité et affinités d'achat (F2).

Les noms, poids et catégories sont fictifs (hypothèse de simulation). La **popularité** suit la courbe
réelle d'Online Retail II (loi de Pareto) et les **compagnons d'achat** viennent des co-achats réels :
le produit fictif de rang i se comporte comme le produit réel de rang i.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from robohive.orders.calibration import load_calibration

NAMES = {
    "electronique": ["Casque audio", "Souris sans fil", "Clavier", "Chargeur USB-C", "Enceinte", "Webcam",
                     "Câble HDMI", "Montre connectée", "Batterie externe", "Clé USB", "Lampe LED", "Routeur"],
    "livres": ["Roman policier", "Bande dessinée", "Manuel Python", "Atlas", "Livre de cuisine", "Biographie",
               "Dictionnaire", "Guide de voyage", "Manga", "Poésie", "Livre photo", "Essai"],
    "mode": ["T-shirt", "Pantalon", "Pull", "Robe", "Manteau", "Sandales", "Chemise", "Baskets", "Sac",
             "Bottines"],
    "maison": ["Mug", "Coussin", "Bougie", "Plaid", "Vase", "Horloge", "Cadre photo", "Panier", "Théière",
               "Boîte à pain", "Torchon", "Guirlande"],
    "epicerie": ["Thé vert", "Café moulu", "Pâtes", "Riz", "Miel", "Biscuits", "Chocolat", "Confiture",
                 "Épices", "Céréales", "Huile d'olive", "Amandes"],
    "jouets": ["Puzzle", "Peluche", "Jeu de cartes", "Voiture miniature", "Poupée", "Briques", "Toupie",
               "Cerf-volant", "Jeu de société", "Pâte à modeler", "Train en bois", "Billes"],
}
# Poids moyen (kg) et dispersion par catégorie : hypothèses de simulation.
WEIGHTS = {"electronique": 0.6, "livres": 0.5, "mode": 0.4, "maison": 0.8, "epicerie": 0.6, "jouets": 0.5}
# Classes de Fashion-MNIST dans l'ordre officiel, alignées sur NAMES["mode"].
FASHION_CLASSES = NAMES["mode"]


@dataclass(frozen=True)
class Sku:
    """Référence produit. `fashion_class` n'est défini que pour la mode (reconnaissance d'image)."""

    id: int
    name: str
    category: str
    weight: float
    popularity: float
    abc: str
    fashion_class: int | None = None


class Catalog:
    """Ensemble des SKU d'un entrepôt, un par étagère."""

    def __init__(self, categories: list[str], seed: int = 7) -> None:
        """Crée un SKU par élément de `categories` (la catégorie de chaque étagère)."""
        data = load_calibration()
        rng = np.random.default_rng(seed)
        n = len(categories)
        popularity = np.resize(np.array(data["popularity"]), n)
        popularity = popularity / popularity.sum()
        cumulative = np.cumsum(popularity)
        shuffled = [categories[i] for i in rng.permutation(n)]
        counters: dict[str, int] = {}
        self.skus: list[Sku] = []
        for rank, category in enumerate(shuffled):
            k = counters.get(category, 0)
            counters[category] = k + 1
            names = NAMES[category]
            variant = k // len(names) + 1
            name = names[k % len(names)] + (f" n°{variant}" if variant > 1 else "")
            # Analyse ABC : A = premiers 60 % des ventes, B = 30 % suivants, C = le reste.
            abc = "A" if cumulative[rank] <= 0.6 else "B" if cumulative[rank] <= 0.9 else "C"
            self.skus.append(Sku(rank, name, category, round(WEIGHTS[category] * rng.uniform(0.6, 1.6), 2),
                                 float(popularity[rank]), abc, k % 10 if category == "mode" else None))
        self.probabilities = popularity
        self.companions: dict[int, tuple[list[int], np.ndarray]] = {}
        for key, values in data["companions"].items():
            kept = [(b, c) for b, c in values if b < n]
            if int(key) < n and kept:
                weights = np.array([c for _, c in kept], dtype=float)
                self.companions[int(key)] = ([b for b, _ in kept], weights / weights.sum())

    def __len__(self) -> int:
        return len(self.skus)

    def __getitem__(self, sku_id: int) -> Sku:
        return self.skus[sku_id]


@lru_cache(maxsize=16)
def build_catalog(categories: tuple[str, ...]) -> Catalog:
    """Catalogue partagé : identique pour toutes les simulations utilisant le même plan."""
    return Catalog(list(categories))
