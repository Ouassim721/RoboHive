"""Réseau imparfait simulé : latence, pertes et partition.

[Cours SMA — défis de l'IAD : communication réseau, tolérance aux pannes] Un système distribué ne peut pas
supposer que tout message arrive. Les protocoles doivent donc prévoir délais et relances.
"""

from __future__ import annotations

import numpy as np

from robohive.communication.acl import ACLMessage
from robohive.core.config import NetworkConfig


class NetworkModel:
    """Décide du sort de chaque message : perdu, ou livré à un pas donné."""

    def __init__(self, config: NetworkConfig, seed: int) -> None:
        self.config = config
        self.rng = np.random.default_rng([seed, 202])

    def delivery_tick(self, message: ACLMessage, tick: int) -> int | None:
        """Pas de livraison, ou `None` si le message est perdu.

        Une partition isole les agents de la liste `partition` : ils se parlent entre eux, mais ne peuvent
        plus joindre les autres.
        """
        isolated = self.config.partition
        if isolated and (message.sender in isolated) != (message.receiver in isolated):
            return None
        if self.config.loss > 0 and self.rng.random() < self.config.loss:
            return None
        # Un message envoyé pendant un pas est lu au mieux au pas suivant.
        return tick + 1 + self.config.latency_ticks
