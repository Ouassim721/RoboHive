"""A3 — Allocation par Contract Net : l'affectation émerge de la négociation.

[Cours SMA — négociation ; cours Architectures — P2P] Personne ne calcule la solution globale. Chaque robot
connaît mieux que quiconque son propre coût (position, batterie, tâches déjà acceptées) et l'annonce.
"""

from __future__ import annotations

from robohive.allocation.base import Allocator
from robohive.communication.acl import ACLMessage
from robohive.communication.protocols.contract_net import ContractNetInitiator


class ContractNetAllocator(Allocator):
    """Enveloppe le protocole Contract Net dans l'interface commune des stratégies."""

    name = "cnp"
    centralized = False
    allows_queue = True  # un robot occupé peut enchérir sur sa prochaine mission

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.protocol = ContractNetInitiator(engine)

    def handle(self, message: ACLMessage) -> None:
        """Transmet les réponses des robots au protocole."""
        self.protocol.handle(message)

    def step(self) -> None:
        """Fait avancer les enchères en cours et en ouvre de nouvelles."""
        self.protocol.step(self.engine.initiator, self.engine.inventory.open_tasks())
