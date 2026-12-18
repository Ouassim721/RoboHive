"""Parameter Server : agréger ce que chacun a appris sans partager ses données (F15).

[Cours Architectures — Parameter Server, Ray Actors : PULL des paramètres, calcul local, PUSH]
[Cours SMA — apprentissage fédéré et confidentialité : seules les Q-tables circulent, jamais les trajets]

Agrégation FedAvg adaptée à une table : pour chaque couple (s,a), moyenne pondérée par le nombre de visites,
    Q(s,a) = Σ_k n_k(s,a) Q_k(s,a) / Σ_k n_k(s,a).
Un robot qui n'a jamais vu un état n'influence donc pas sa valeur ; un couple que personne n'a visité reste inchangé.
"""

from __future__ import annotations

import numpy as np


def federated_average(current: np.ndarray, tables: list[np.ndarray], visits: list[np.ndarray]) -> np.ndarray:
    """Moyenne pondérée par les visites."""
    weight = np.sum(visits, axis=0)
    total = np.sum([n * q for n, q in zip(visits, tables, strict=True)], axis=0)
    return np.where(weight > 0, total / np.maximum(weight, 1), current)


class ParameterServer:
    """Détient la Q-table commune. Instancié comme acteur Ray par `make_server`."""

    def __init__(self, table: np.ndarray) -> None:
        self.table, self.version = table.copy(), 0
        self.waiting: list[tuple[np.ndarray, np.ndarray]] = []

    def pull(self) -> np.ndarray:
        """Donne la version courante."""
        return self.table

    def push(self, table: np.ndarray, visits: np.ndarray) -> int:
        """Reçoit la contribution d'un participant."""
        self.waiting.append((table, visits))
        return len(self.waiting)

    def aggregate(self) -> int:
        """Fusionne les contributions reçues (tour synchrone) et publie une nouvelle version."""
        tables, visits = zip(*self.waiting, strict=True)
        self.table = federated_average(self.table, list(tables), list(visits))
        self.waiting = []
        self.version += 1
        return self.version


def make_server(table: np.ndarray):
    """[Cours — Ray Actor : un objet distant qui garde son état] Crée le serveur sur le cluster Ray."""
    import ray

    return ray.remote(ParameterServer).options(num_cpus=0).remote(table)
