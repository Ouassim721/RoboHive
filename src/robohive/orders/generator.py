"""Générateur de commandes réaliste (F2).

Les arrivées suivent un **processus de Poisson non homogène** : à chaque pas, le nombre de commandes suit
une loi de Poisson de moyenne  λ(t) = débit du jour × profil horaire × multiplicateur × pic.
Le profil horaire, la taille des paniers, la popularité et les co-achats viennent de données réelles
(voir `calibration.py`). Même graine = même flux de commandes, quelle que soit la stratégie testée :
c'est la condition d'une comparaison équitable (§9.2).
"""

from __future__ import annotations

import numpy as np

from robohive.core.config import PeakConfig, SimConfig
from robohive.orders.calibration import load_calibration
from robohive.orders.catalog import Catalog

# Les ventes réelles sont concentrées entre 8 h et 18 h (grossiste) ; un site grand public vend aussi le
# soir. On mélange le profil réel avec une bosse à 19 h. Part du mélange : hypothèse de simulation.
EVENING_SHARE = 0.30


def hourly_profile() -> np.ndarray:
    """Profil horaire normalisé (moyenne 1 sur 6 h - 22 h), interpolable entre les heures."""
    real = np.array(load_calibration()["hourly"])
    hours = np.arange(24)
    evening = np.exp(-0.5 * ((hours - 19) / 1.6) ** 2)
    mixed = (1 - EVENING_SHARE) * real + EVENING_SHARE * evening / evening.sum()
    mixed = np.maximum(mixed, 0.12 * mixed.max() * ((hours >= 6) & (hours < 22)))
    return mixed / mixed[6:22].mean()


def season_factor(weekday: int, month: int) -> float:
    """Effet du jour et du mois, tiré des ventes réelles (1 = jour moyen).

    Le samedi, fermé dans les données, reçoit 0,35 (hypothèse). Ce facteur sert à fabriquer l'historique de
    la prévision ; dans une simulation, `rate_per_hour` est directement le débit moyen du jour simulé.
    """
    data = load_calibration()
    return (data["weekday"][weekday] or 0.35) * data["month"][month - 1]


def peak_factor(hour: float, peaks: list[PeakConfig]) -> float:
    """Multiplicateur dû aux pics actifs à l'heure donnée."""
    factor = 1.0
    for peak in peaks:
        if peak.hour <= hour < peak.hour + peak.duration:
            factor *= peak.factor
    return factor


class OrderGenerator:
    """Produit les commandes d'une simulation : contenu, priorité, transporteur."""

    def __init__(self, config: SimConfig, catalog: Catalog, n_carriers: int) -> None:
        """`n_carriers` : nombre de quais d'expédition, un par transporteur."""
        self.config, self.catalog, self.n_carriers = config, catalog, n_carriers
        self.rng = np.random.default_rng([config.seed, 101])
        self.profile = hourly_profile()
        data = load_calibration()
        sizes = [(int(k), v) for k, v in data["basket_lines"].items() if int(k) <= config.orders.max_lines]
        self.sizes = [k for k, _ in sizes]
        weights = np.array([v for _, v in sizes])
        self.size_weights = weights / weights.sum()
        self.priorities = list(config.orders.priority_mix)
        mix = np.array(list(config.orders.priority_mix.values()))
        self.priority_weights = mix / mix.sum()

    def rate(self, hour: float, include_hidden: bool = True) -> float:
        """Nombre moyen de commandes par heure attendu à cette heure.

        `include_hidden=False` ignore les pics non annoncés (ce que sait le service marketing).
        """
        h = hour % 24
        low, high = int(h), (int(h) + 1) % 24
        base = self.profile[low] * (1 - h % 1) + self.profile[high] * (h % 1)
        peaks = [p for p in self.config.orders.peaks if include_hidden or p.announced]
        cfg = self.config.orders
        return cfg.rate_per_hour * cfg.multiplier * base * peak_factor(h, peaks)

    def arrivals(self, hour: float) -> int:
        """Tire le nombre de commandes reçues pendant ce pas de temps."""
        return int(self.rng.poisson(self.rate(hour) * self.config.tick_seconds / 3600))

    def basket(self, rng: np.random.Generator | None = None) -> dict[int, int]:
        """Compose un panier : un premier article populaire, puis souvent ses compagnons d'achat."""
        rng = rng or self.rng
        size = int(rng.choice(self.sizes, p=self.size_weights))
        first = int(rng.choice(len(self.catalog), p=self.catalog.probabilities))
        chosen = [first]
        while len(chosen) < size:
            companions = self.catalog.companions.get(chosen[-1])
            if companions and rng.random() < 0.65:
                candidate = int(rng.choice(companions[0], p=companions[1]))
            else:
                candidate = int(rng.choice(len(self.catalog), p=self.catalog.probabilities))
            if candidate not in chosen:
                chosen.append(candidate)
            elif rng.random() < 0.3:
                break  # panier déjà cohérent : on ne force pas
        return {sku: int(1 + (rng.random() < 0.25)) for sku in chosen}

    def draw(self) -> tuple[dict[int, int], str, int]:
        """Tire une commande complète : lignes, priorité, transporteur."""
        priority = self.priorities[int(self.rng.choice(len(self.priorities), p=self.priority_weights))]
        return self.basket(), priority, int(self.rng.integers(self.n_carriers))
