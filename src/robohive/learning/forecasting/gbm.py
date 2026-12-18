"""Prévision par gradient boosting (F8).

Idée : additionner beaucoup de petits arbres, chacun corrigeant les erreurs des précédents. La perte de
**Poisson** convient à des comptages : elle garantit des prévisions positives et tolère une variance qui
croît avec la moyenne. L'arrêt anticipé, mesuré sur une période **postérieure** à l'entraînement, évite le
sur-apprentissage.
"""

from __future__ import annotations

import lightgbm
import numpy as np
import pandas as pd

PARAMS = {"objective": "poisson", "learning_rate": 0.05, "num_leaves": 31, "min_data_in_leaf": 40,
          "feature_fraction": 0.9, "bagging_fraction": 0.8, "bagging_freq": 1, "num_threads": 4, "verbose": -1,
          "seed": 1, "deterministic": True, "force_row_wise": True}


def train_gbm(train: pd.DataFrame, valid: pd.DataFrame, features: list[str], target: str = "orders"
              ) -> lightgbm.Booster:
    """Entraîne sur `train` et s'arrête quand l'erreur sur `valid` ne baisse plus."""
    data = lightgbm.Dataset(train[features], train[target])
    check = lightgbm.Dataset(valid[features], valid[target], reference=data)
    return lightgbm.train(PARAMS, data, num_boost_round=1500, valid_sets=[check],
                          callbacks=[lightgbm.early_stopping(60, verbose=False)])


def predict_gbm(model: lightgbm.Booster, table: pd.DataFrame, features: list[str]) -> np.ndarray:
    """Prévision positive."""
    return np.maximum(0.0, model.predict(table[features]))
