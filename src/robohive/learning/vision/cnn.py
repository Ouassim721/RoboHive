"""Réseau de neurones convolutif pour reconnaître les articles de mode (F10, Deep Learning).

Une **convolution** fait glisser de petits filtres sur l'image : les premiers détectent des bords, les suivants des
formes (manche, semelle). Le **max-pooling** réduit l'image et rend la réponse peu sensible à un léger décalage.
La sortie est un score par classe ; `softmax` la transforme en probabilités.

**Calibration** : un réseau est souvent trop sûr de lui. On divise les scores par une « température » T réglée sur des
images de validation, pour que « 90 % de confiance » signifie réellement environ 9 bonnes réponses sur 10. C'est
indispensable ici : c'est cette confiance qui décide d'appeler, ou non, une personne.
"""

from __future__ import annotations

import torch
from torch import nn


class FashionCNN(nn.Module):
    """Deux blocs convolutifs puis deux couches denses (environ 220 000 paramètres)."""

    def __init__(self, n_classes: int = 10) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(), nn.MaxPool2d(2),   # 28 -> 14
            nn.Conv2d(32, 64, 3, padding=1), nn.BatchNorm2d(64), nn.ReLU(), nn.MaxPool2d(2))  # 14 -> 7
        self.classifier = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(64 * 7 * 7, 64), nn.ReLU(),
                                        nn.Linear(64, n_classes))

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        """Images (lot, 1, 28, 28) entre 0 et 1 -> scores (lot, 10)."""
        return self.classifier(self.features(images))


def fit_temperature(logits: torch.Tensor, labels: torch.Tensor) -> float:
    """Température qui minimise l'entropie croisée sur la validation (recherche sur une grille)."""
    grid = torch.linspace(0.5, 3.0, 101)
    losses = torch.stack([nn.functional.cross_entropy(logits / t, labels) for t in grid])
    return float(grid[losses.argmin()])
