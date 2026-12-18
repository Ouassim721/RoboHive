"""Service de reconnaissance des articles à la réception (F10).

[Cours Architectures — client-serveur pour l'inférence] Les palettes de **mode** sont photographiées ; le
CNN donne une classe et une confiance. Les autres catégories portent un code-barres, toujours lisible.

Les prédictions du CNN sur les images de test sont calculées une fois à l'entraînement et enregistrées
(`models/vision_samples.npz`). La simulation rejoue donc de **vraies** réponses du réseau, y compris ses
erreurs, sans avoir à charger PyTorch dans chaque processus Ray.
"""

from __future__ import annotations

import base64
from functools import lru_cache

import numpy as np

from robohive.core.config import ROOT, VisionConfig
from robohive.orders.catalog import FASHION_CLASSES, Catalog
from robohive.orders.orders import Pallet

SAMPLES_PATH = ROOT / "models" / "vision_samples.npz"


@lru_cache(maxsize=1)
def load_samples() -> dict[str, np.ndarray] | None:
    """Images de test et réponses du CNN, ou `None` avant l'entraînement."""
    if not SAMPLES_PATH.exists():
        return None
    with np.load(SAMPLES_PATH) as data:
        return {key: data[key] for key in data.files}


class VisionService:
    """Identifie une palette et décide de son emplacement apparent."""

    def __init__(self, config: VisionConfig, catalog: Catalog, seed: int) -> None:
        self.config, self.catalog = config, catalog
        self.rng = np.random.default_rng([seed, 505])
        self.samples = load_samples() if config.enabled else None
        self.by_class: dict[int, list[int]] = {}
        for sku in catalog.skus:
            if sku.fashion_class is not None:
                self.by_class.setdefault(sku.fashion_class, []).append(sku.id)

    def identify(self, pallet: Pallet) -> dict:
        """Lit le code-barres ou interroge le CNN ; renseigne `pallet.target_sku` et la confiance."""
        sku = self.catalog[pallet.sku]
        result = {"sku": sku.name, "categorie": sku.category, "label": sku.name, "confidence": 1.0,
                  "methode": "code-barres", "correct": True, "image": None}
        pallet.target_sku = pallet.sku
        if sku.fashion_class is None or self.samples is None:
            return result
        indices = np.flatnonzero(self.samples["labels"] == sku.fashion_class)
        pallet.sample = int(self.rng.choice(indices))
        pallet.predicted_class = int(self.samples["predictions"][pallet.sample])
        pallet.confidence = float(self.samples["confidences"][pallet.sample])
        if pallet.predicted_class != sku.fashion_class:
            # Le réseau se trompe de classe : la palette partirait vers un produit de la mauvaise classe.
            pallet.target_sku = int(self.rng.choice(self.by_class[pallet.predicted_class]))
        image = base64.b64encode(self.samples["images"][pallet.sample].tobytes()).decode()
        return result | {"label": FASHION_CLASSES[pallet.predicted_class], "confidence": pallet.confidence,
                         "methode": "CNN", "correct": pallet.predicted_class == sku.fashion_class, "image": image}
