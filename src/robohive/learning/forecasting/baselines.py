"""Références simples de la prévision (F8).

Un modèle d'apprentissage n'a d'intérêt que s'il bat ces deux règles, qui ne coûtent rien :
- **naïve saisonnière** : « comme la semaine dernière, même jour, même heure » (référence obligatoire) ;
- **moyenne saisonnière** : moyenne des quatre dernières semaines, moins sensible à un jour exceptionnel.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def seasonal_naive(table: pd.DataFrame) -> np.ndarray:
    """Valeur du même créneau, sept jours plus tôt."""
    return table["lag_7d"].to_numpy()


def seasonal_mean(table: pd.DataFrame) -> np.ndarray:
    """Moyenne du même créneau sur les quatre semaines précédentes."""
    return table["mean_4w"].to_numpy()
