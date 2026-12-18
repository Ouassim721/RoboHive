"""Transport des messages : une interface, deux réalisations (F14).

[Cours SMA — interaction directe par messages ACL ; Cours Architectures — P2P]
`MessageBus` définit le contrat. `LocalBus` livre en mémoire (campagnes rapides) ; `SpadeBus`
(`spade_bus.py`) livre par de vrais agents SPADE sur XMPP. Les agents ignorent lequel est utilisé : leur
logique est donc strictement identique dans les deux cas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter, deque

from robohive.communication.acl import ACLMessage
from robohive.communication.network import NetworkModel


class MessageBus(ABC):
    """Contrat commun : inscrire un agent, envoyer, avancer d'un pas, relever sa boîte."""

    def __init__(self, network: NetworkModel, history: int = 400) -> None:
        self.network = network
        self.tick = 0
        self.mailboxes: dict[str, list[ACLMessage]] = {}
        self.sent: Counter[str] = Counter()
        self.lost = 0
        self.history: deque[ACLMessage] = deque(maxlen=history)

    def register(self, name: str) -> None:
        """Crée la boîte aux lettres d'un agent."""
        self.mailboxes.setdefault(name, [])

    def unregister(self, name: str) -> None:
        """Ferme la boîte d'un agent retiré."""
        self.mailboxes.pop(name, None)

    def send(self, message: ACLMessage) -> None:
        """Envoie un message : comptage, historique, puis passage par le réseau imparfait."""
        message.tick = self.tick
        self.sent[message.performative.value] += 1
        self.history.append(message)
        delivery = self.network.delivery_tick(message, self.tick)
        if delivery is None:
            self.lost += 1
        else:
            self._transport(message, delivery)

    def receive(self, name: str) -> list[ACLMessage]:
        """Relève (et vide) la boîte aux lettres d'un agent."""
        messages, self.mailboxes[name] = self.mailboxes.get(name, []), []
        return messages

    @abstractmethod
    def _transport(self, message: ACLMessage, delivery: int) -> None:
        """Achemine un message qui doit arriver au pas `delivery`."""

    @abstractmethod
    def advance(self, tick: int) -> None:
        """Passe au pas `tick` et dépose dans les boîtes les messages arrivés."""

    def close(self) -> None:  # noqa: B027 (facultatif : seul SpadeBus a des connexions à fermer)
        """Libère les ressources du transport (rien à faire en mémoire)."""


class LocalBus(MessageBus):
    """Transport en mémoire, déterministe et rapide."""

    def __init__(self, network: NetworkModel) -> None:
        super().__init__(network)
        self._in_flight: dict[int, list[ACLMessage]] = {}

    def _transport(self, message: ACLMessage, delivery: int) -> None:
        self._in_flight.setdefault(delivery, []).append(message)

    def advance(self, tick: int) -> None:
        self.tick = tick
        for message in self._in_flight.pop(tick, []):
            if message.receiver in self.mailboxes:
                self.mailboxes[message.receiver].append(message)
