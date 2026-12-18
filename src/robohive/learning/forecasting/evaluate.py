"""Évaluation honnête de la prévision (F8) : découpage **chronologique**, jamais aléatoire.

Mélanger les jours au hasard laisserait le modèle apprendre sur le futur et surestimerait sa qualité. On
entraîne donc sur le passé, on règle sur la période suivante, et on ne regarde la dernière qu'une fois.

    MAE  = moyenne |réel - prévu|            (en commandes par créneau)
    RMSE = racine(moyenne (réel - prévu)²)   (pénalise les grosses erreurs)
    WAPE = somme |réel - prévu| / somme réel (erreur en part du volume)
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def chronological_split(table: pd.DataFrame, train_end: str, valid_end: str
                        ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Entraînement, validation, test : trois périodes qui se suivent sans se chevaucher."""
    date = table["date"]
    return (table[date < train_end], table[(date >= train_end) & (date < valid_end)], table[date >= valid_end])


def scores(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """Les trois erreurs."""
    error = np.asarray(actual, dtype=float) - predicted
    return {"MAE": float(np.abs(error).mean()), "RMSE": float(np.sqrt((error**2).mean())),
            "WAPE": float(np.abs(error).sum() / max(1e-9, np.sum(actual)))}
