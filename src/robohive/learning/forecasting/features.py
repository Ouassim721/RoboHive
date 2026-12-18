"""Variables explicatives de la prévision (F8).

Chaque créneau de 30 minutes est décrit par des variables **connues à l'avance** (calendrier, promotions)
et par des valeurs **passées** (même créneau la veille et la semaine précédente). Aucune variable n'utilise
le futur : c'est la condition d'une évaluation honnête.

L'heure est encodée sur un cercle, (sin 2πh/24, cos 2πh/24), pour que 23 h soit proche de 0 h.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from robohive.core.config import PeakConfig, SimConfig

SLOT_MINUTES = 30
CALENDAR = ["hour", "hour_sin", "hour_cos", "weekday", "month", "holiday", "promo"]


def calendar_features(hours: np.ndarray, weekday: np.ndarray, month: np.ndarray, holiday: np.ndarray,
                      promo: np.ndarray) -> pd.DataFrame:
    """Assemble les variables calendaires (une ligne par créneau)."""
    angle = 2 * np.pi * hours / 24
    return pd.DataFrame({"hour": hours, "hour_sin": np.sin(angle), "hour_cos": np.cos(angle),
                         "weekday": weekday, "month": month, "holiday": holiday, "promo": promo},
                        columns=CALENDAR)


def promo_levels(hours: np.ndarray, peaks: list[PeakConfig]) -> np.ndarray:
    """Intensité promotionnelle annoncée pour chaque créneau (1 = aucune promotion)."""
    levels = np.ones(len(hours))
    for peak in peaks:
        if peak.announced:
            levels[(hours >= peak.hour) & (hours < peak.hour + peak.duration)] *= peak.factor
    return levels


def day_features(config: SimConfig) -> pd.DataFrame:
    """Variables des 48 créneaux de la journée simulée."""
    hours = (np.arange(24 * 60 // SLOT_MINUTES) + 0.5) * SLOT_MINUTES / 60
    n = len(hours)
    return calendar_features(hours, np.full(n, config.weekday), np.full(n, config.month), np.zeros(n),
                             promo_levels(hours, config.orders.peaks))
