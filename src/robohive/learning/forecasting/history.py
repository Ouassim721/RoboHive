"""Historiques de commandes utilisés pour entraîner et évaluer la prévision (F8).

- `retail_history` : ventes **réelles** (Online Retail II), de décembre 2009 à décembre 2011. C'est sur elles
  que les méthodes sont comparées ;
- `site_history` : deux ans d'activité **simulée** de l'entrepôt RoboHive, promotions comprises. Les ventes
  réelles n'indiquent pas les promotions ; le modèle du site doit pourtant apprendre à réagir à leur annonce.

Dans les deux cas, une ligne = un créneau de 30 minutes d'un jour, avec des variables connues la veille.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from robohive.core.config import PeakConfig
from robohive.learning.forecasting.features import SLOT_MINUTES, calendar_features, promo_levels
from robohive.orders.calibration import load_retail
from robohive.orders.generator import hourly_profile, season_factor

FIRST_SLOT, LAST_SLOT = 12, 42  # 6 h - 21 h : aucune vente en dehors
PER_HOUR = 60 // SLOT_MINUTES
# Jours fériés d'Angleterre et du pays de Galles, connus à l'avance.
HOLIDAYS = pd.to_datetime([
    "2010-01-01", "2010-04-02", "2010-04-05", "2010-05-03", "2010-05-31", "2010-08-30", "2010-12-27", "2010-12-28",
    "2011-01-03", "2011-04-22", "2011-04-25", "2011-04-29", "2011-05-02", "2011-05-30", "2011-08-29", "2011-12-26",
    "2011-12-27"])
PAST = ["lag_7d", "lag_14d", "mean_4w", "total_7d", "total_28d"]


def retail_matrix() -> pd.DataFrame:
    """Nombre de commandes réelles : une ligne par jour, une colonne par créneau de 30 minutes."""
    orders = load_retail().groupby("Invoice")["InvoiceDate"].min()
    slots = orders.dt.hour * PER_HOUR + orders.dt.minute // SLOT_MINUTES
    counts = pd.crosstab(orders.dt.normalize(), slots)
    days = pd.date_range(counts.index.min(), counts.index.max(), freq="D")
    return counts.reindex(index=days, columns=range(FIRST_SLOT, LAST_SLOT), fill_value=0)


def to_table(matrix: pd.DataFrame, holiday: np.ndarray, promo: np.ndarray | None = None) -> pd.DataFrame:
    """Transforme la matrice jours × créneaux en tableau d'apprentissage.

    Les valeurs passées sont décalées d'au moins sept jours : la prévision d'une journée entière est donc
    possible la veille, sans jamais regarder le futur.
    """
    n_days, n_slots = matrix.shape
    hours = np.tile((matrix.columns.to_numpy() + 0.5) / PER_HOUR, n_days)
    dates = matrix.index.repeat(n_slots)
    table = calendar_features(hours, dates.day_of_week.to_numpy(), dates.month.to_numpy(), np.repeat(holiday, n_slots),
                              np.ones(n_days * n_slots) if promo is None else promo.ravel())
    daily = matrix.sum(axis=1)
    table["lag_7d"] = matrix.shift(7).to_numpy().ravel()
    table["lag_14d"] = matrix.shift(14).to_numpy().ravel()
    table["mean_4w"] = np.mean([matrix.shift(7 * k).to_numpy() for k in (1, 2, 3, 4)], axis=0).ravel()
    table["total_7d"] = np.repeat(daily.shift(7).to_numpy(), n_slots)
    # Fenêtre terminée la veille de la prévision.
    table["total_28d"] = np.repeat(daily.shift(1).rolling(28).mean().to_numpy(), n_slots)
    table.insert(0, "date", dates)
    table["orders"] = matrix.to_numpy().ravel()
    return table.dropna().reset_index(drop=True)


def retail_history() -> pd.DataFrame:
    """Tableau d'apprentissage issu des ventes réelles."""
    matrix = retail_matrix()
    return to_table(matrix, matrix.index.isin(HOLIDAYS).astype(float))


def site_history(days: int = 730, mean_orders: float = 12.0, seed: int = 11) -> pd.DataFrame:
    """Historique simulé du site : saisonnalité réelle, promotions annoncées, tirages de Poisson.

    `mean_orders` : nombre moyen de commandes par créneau un jour ordinaire. Le modèle n'a pas accès à la
    formule : il ne voit que des comptages bruités, comme dans un véritable entrepôt.
    """
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=days, freq="D")
    hours = (np.arange(24 * PER_HOUR) + 0.5) / PER_HOUR
    profile = np.interp(hours, np.arange(25), np.append(hourly_profile(), hourly_profile()[0]))
    promo = np.ones((days, len(hours)))
    for day in np.flatnonzero(rng.random(days) < 0.3):
        peak = PeakConfig(hour=float(rng.integers(16, 41)) / 2, duration=float(rng.integers(2, 6)) / 2,
                          factor=float(rng.uniform(1.5, 5.0)))
        promo[day] = promo_levels(hours, [peak])
    season = np.array([season_factor(d.day_of_week, d.month) for d in dates])
    counts = rng.poisson(mean_orders * season[:, None] * profile * promo)
    matrix = pd.DataFrame(counts, index=dates, columns=range(len(hours)))
    table = to_table(matrix, np.zeros(days), promo)
    table["relative"] = table["orders"] / mean_orders
    return table
