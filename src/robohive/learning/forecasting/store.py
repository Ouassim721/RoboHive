"""Lecture des modèles de prévision enregistrés dans `models/`."""

from __future__ import annotations

from functools import lru_cache

from robohive.core.config import ROOT

GBM_PATH = ROOT / "models" / "forecast_gbm.txt"


@lru_cache(maxsize=1)
def load_gbm():
    """Modèle LightGBM de la demande du site, ou `None` s'il n'a pas encore été entraîné."""
    if not GBM_PATH.exists():
        return None
    import lightgbm

    return lightgbm.Booster(model_file=str(GBM_PATH))
