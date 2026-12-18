"""Lecture et écriture des Q-tables dans `models/`."""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from robohive.core.config import ROOT

MODELS = ROOT / "models"
TABLES = {"programmation_dynamique": "q_dp.npy", "q_learning": "q_learning.npy", "federe": "q_federated.npy"}


def save_q_table(name: str, table: np.ndarray) -> None:
    """Enregistre une Q-table (240 états × 3 actions)."""
    MODELS.mkdir(exist_ok=True)
    np.save(MODELS / TABLES[name], table.astype(np.float64))
    load_q_table.cache_clear()


@lru_cache(maxsize=4)
def load_q_table(name: str = "q_learning") -> np.ndarray:
    """Q-table enregistrée ; à défaut, solution de la programmation dynamique (calculée en une seconde)."""
    path = MODELS / TABLES[name]
    if path.exists():
        return np.load(path)
    from robohive.learning.rl.dynamic_programming import value_iteration
    from robohive.learning.rl.mdp import build_mdp

    return value_iteration(build_mdp()).Q
