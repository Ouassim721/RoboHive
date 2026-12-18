"""Entraîne le CNN de la réception sur Fashion-MNIST, sur processeur (F10).

Source : Xiao, Rasul et Vollgraf (2017), *Fashion-MNIST* (Zalando Research, licence MIT).
55 000 images d'entraînement, 5 000 de validation (choix de l'époque, température), 10 000 de test vues une seule fois.

Sorties : `models/vision_cnn.pt`, un échantillon d'images de test avec les réponses du réseau
(`models/vision_samples.npz`, rejoué par la simulation) et les mesures `experiments/results/vision.json`.

Usage : python -m robohive.learning.vision.train [--epochs 4]
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time

import numpy as np
import torch
from torch import nn

from robohive.core.config import ROOT
from robohive.learning.vision.classifier_service import SAMPLES_PATH
from robohive.learning.vision.cnn import FashionCNN, fit_temperature
from robohive.orders.catalog import FASHION_CLASSES

RAW = ROOT / "data" / "raw" / "fashion"
SAMPLE_SIZE = 1000


def read_split(prefix: str) -> tuple[np.ndarray, np.ndarray]:
    """Lit le format IDX : en-tête de 16 octets (images) ou 8 octets (étiquettes), puis les octets bruts."""
    with gzip.open(RAW / f"{prefix}-images-idx3-ubyte.gz") as file:
        images = np.frombuffer(file.read(), np.uint8, offset=16).reshape(-1, 28, 28)
    with gzip.open(RAW / f"{prefix}-labels-idx1-ubyte.gz") as file:
        labels = np.frombuffer(file.read(), np.uint8, offset=8)
    return images, labels


def to_tensor(images: np.ndarray) -> torch.Tensor:
    """Octets -> nombres entre 0 et 1, avec une dimension de canal."""
    return torch.from_numpy(images.copy()).float().div_(255).unsqueeze(1)


@torch.no_grad()
def predict(model: nn.Module, images: torch.Tensor) -> torch.Tensor:
    """Scores du réseau, par lots."""
    model.eval()
    return torch.cat([model(batch) for batch in images.split(1000)])


def train(epochs: int, seed: int = 1) -> dict:
    """Entraîne, calibre, évalue et enregistre."""
    torch.manual_seed(seed)
    torch.set_num_threads(8)
    images, labels = read_split("train")
    order = np.random.default_rng(seed).permutation(len(images))
    fit, check = order[:55_000], order[55_000:]
    x, y = to_tensor(images[fit]), torch.from_numpy(labels[fit].astype(np.int64))
    x_check, y_check = to_tensor(images[check]), torch.from_numpy(labels[check].astype(np.int64))

    model = FashionCNN()
    optimizer = torch.optim.Adam(model.parameters(), lr=2e-3)
    steps = epochs * (len(x) // 128 + 1)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=4e-3, total_steps=steps)
    best, history = -1.0, []
    for epoch in range(1, epochs + 1):
        model.train()
        for batch in torch.randperm(len(x)).split(128):
            loss = nn.functional.cross_entropy(model(x[batch]), y[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
        accuracy = float((predict(model, x_check).argmax(1) == y_check).float().mean())
        history.append(round(accuracy, 4))
        print(f"époque {epoch} : {accuracy:.1%} sur la validation", flush=True)
        if accuracy > best:
            best, state = accuracy, {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(state)
    temperature = fit_temperature(predict(model, x_check), y_check)

    test_images, test_labels = read_split("t10k")
    probabilities = (predict(model, to_tensor(test_images)) / temperature).softmax(1).numpy()
    return finish(model, temperature, history, test_images, test_labels, probabilities)


def finish(model: nn.Module, temperature: float, history: list[float], images: np.ndarray, labels: np.ndarray,
           probabilities: np.ndarray) -> dict:
    """Mesures sur le test, puis enregistrement du modèle et de l'échantillon rejoué par la simulation."""
    predicted, confidence = probabilities.argmax(1), probabilities.max(1)
    right = predicted == labels
    confusion = np.zeros((10, 10), int)
    np.add.at(confusion, (labels, predicted), 1)
    thresholds = {f"{t:.2f}": {"automatique": round(float((confidence >= t).mean()), 4),
                               "erreur_automatique": round(float((~right[confidence >= t]).mean()), 4)}
                  for t in (0.0, 0.6, 0.7, 0.8, 0.9, 0.95)}
    report = {"exactitude_test": round(float(right.mean()), 4), "validation_par_epoque": history,
              "temperature": round(temperature, 3), "confiance_moyenne": round(float(confidence.mean()), 4),
              "seuils": thresholds, "classes": FASHION_CLASSES, "confusion": confusion.tolist(),
              "parametres": sum(p.numel() for p in model.parameters())}
    torch.save({"etat": model.state_dict(), "temperature": temperature}, ROOT / "models" / "vision_cnn.pt")
    chosen = np.random.default_rng(3).choice(len(images), SAMPLE_SIZE, replace=False)
    np.savez_compressed(SAMPLES_PATH, images=images[chosen], labels=labels[chosen].astype(np.int64),
                        predictions=predicted[chosen].astype(np.int64), confidences=confidence[chosen])
    (ROOT / "experiments" / "results" / "vision.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")
    return report


def main() -> None:
    """Point d'entrée."""
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=4)
    start = time.perf_counter()
    report = train(parser.parse_args().epochs)
    print({k: report[k] for k in ("exactitude_test", "temperature", "confiance_moyenne", "seuils", "parametres")})
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
