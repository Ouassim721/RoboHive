"""Transport SPADE : les messages voyagent entre de vrais agents XMPP (F14).

[Cours Architectures — SPADE : « Feu_A parle à Feu_B en utilisant FIPA-ACL (XMPP) »]
[TP Q-Learning/SPADE — agents, comportements, comptes XMPP]

Chaque agent de RoboHive possède ici un agent SPADE doté d'une adresse XMPP. Envoyer = son agent SPADE
émet un message XMPP ; recevoir = son comportement cyclique dépose le message dans sa boîte aux lettres.

**Synchronisation (§12.2)** : la simulation avance par pas, XMPP est asynchrone. À chaque pas, on attend
l'arrivée des messages en vol pendant une **fenêtre bornée** (`WINDOW_SECONDS`). Passé ce délai, la
simulation continue : un message tardif sera lu plus tard, et les délais des protocoles font le reste. Un
robot sans réponse reste simplement sur place : c'est le repli sûr.
"""

from __future__ import annotations

import asyncio
import os
import re
import threading
import unicodedata
from concurrent.futures import Future

from spade.agent import Agent
from spade.behaviour import CyclicBehaviour
from spade.message import Message

from robohive.communication.acl import ACLMessage
from robohive.communication.bus import MessageBus
from robohive.communication.network import NetworkModel

WINDOW_SECONDS = 0.5
START_TIMEOUT = 20


def xmpp_user(name: str) -> str:
    """Nom de compte XMPP valide : sans accent, espace ni majuscule (« station A » -> « station-a »)."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "rh-" + re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


class GatewayAgent(Agent):
    """Agent SPADE d'un membre du système : il porte son identité sur le réseau XMPP."""

    def __init__(self, jid: str, password: str, port: int, name: str, bus: SpadeBus) -> None:
        super().__init__(jid, password, port=port, verify_security=False)
        self.member, self.bus = name, bus

    class Listen(CyclicBehaviour):
        """Comportement cyclique : attend un message et le remet à la boîte aux lettres."""

        async def run(self) -> None:
            message = await self.receive(timeout=1)
            if message:
                self.agent.bus.on_received(self.agent.member, ACLMessage.from_json(message.body))

    async def setup(self) -> None:
        """Appelé par SPADE après la connexion."""
        self.add_behaviour(self.Listen())


class SpadeBus(MessageBus):
    """Transport réseau réel, avec la même interface que `LocalBus`."""

    def __init__(self, network: NetworkModel) -> None:
        super().__init__(network)
        self.host = os.environ.get("ROBOHIVE_XMPP_HOST", "localhost")
        self.port = int(os.environ.get("ROBOHIVE_XMPP_PORT", "5222"))
        self.password = os.environ.get("ROBOHIVE_XMPP_PASSWORD", "robohive-local")
        self.agents: dict[str, GatewayAgent] = {}
        self._connecting: dict[str, tuple[GatewayAgent, Future]] = {}
        self.timeouts = 0
        self._arrived: list[tuple[str, ACLMessage]] = []
        self._held: list[tuple[int, ACLMessage]] = []  # messages retardés par la latence simulée
        self._in_flight = 0
        self._state = threading.Condition()
        # SPADE vit dans sa propre boucle asyncio, dans un fil séparé de la simulation.
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True, name="spade")
        self._thread.start()

    def register(self, name: str) -> None:
        """Crée la boîte aux lettres et lance la connexion de l'agent SPADE, sans l'attendre.

        Les connexions se font en parallèle : une par une, une flotte mettrait plus de 30 s à démarrer.
        """
        super().register(name)
        if name in self.agents or name in self._connecting:
            return
        agent = GatewayAgent(f"{xmpp_user(name)}@{self.host}", self.password, self.port, name, self)
        future = asyncio.run_coroutine_threadsafe(agent.start(auto_register=True), self.loop)
        self._connecting[name] = (agent, future)

    def _wait_connections(self) -> None:
        """Attend la fin des connexions en cours : aucun message ne part avant que tout le monde soit là."""
        connecting, self._connecting = self._connecting, {}
        for name, (agent, future) in connecting.items():
            try:
                future.result(START_TIMEOUT)
            except Exception as error:
                raise ConnectionError(
                    f"Connexion XMPP impossible ({self.host}:{self.port}) : {error}. Lancer le serveur avec "
                    "« docker compose -f docker/docker-compose.yml up -d xmpp ».") from error
            self.agents[name] = agent

    def _transport(self, message: ACLMessage, delivery: int) -> None:
        self._held.append((delivery, message))

    def advance(self, tick: int) -> None:
        """Émet les messages dus, puis attend leur arrivée pendant la fenêtre bornée."""
        self.tick = tick
        if self._connecting:
            self._wait_connections()
        due = [m for t, m in self._held if t <= tick]
        self._held = [(t, m) for t, m in self._held if t > tick]
        due = [m for m in due if m.receiver in self.agents and m.sender in self.agents]
        if due:
            with self._state:
                self._in_flight += len(due)
            asyncio.run_coroutine_threadsafe(self._emit(due), self.loop)
        with self._state:
            if not self._state.wait_for(lambda: self._in_flight <= 0, timeout=WINDOW_SECONDS):
                self.timeouts += 1
                self._in_flight = 0  # les retardataires seront lus à un pas suivant
            arrived, self._arrived = self._arrived, []
        # XMPP ne garantit pas l'ordre entre expéditeurs : on trie pour rester reproductible.
        for receiver, message in sorted(arrived, key=lambda item: item[1].id):
            if receiver in self.mailboxes:
                self.mailboxes[receiver].append(message)

    async def _emit(self, messages: list[ACLMessage]) -> None:
        """Envoie par XMPP, chaque message partant du client de l'agent SPADE de son expéditeur.

        Attention : `behaviour.send` livrerait en mémoire, car SPADE court-circuite le serveur quand les deux
        agents vivent dans le même processus. On passe donc par le client XMPP : le message traverse vraiment
        le serveur, comme il le ferait entre deux machines.
        """
        for message in messages:
            stanza = Message(to=f"{xmpp_user(message.receiver)}@{self.host}", body=message.to_json())
            stanza.set_metadata("performative", message.performative.value.lower())
            stanza.set_metadata("ontology", message.ontology)
            stanza.prepare(self.agents[message.sender].client).send()

    def on_received(self, receiver: str, message: ACLMessage) -> None:
        """Appelé par l'agent SPADE destinataire à l'arrivée d'un message."""
        with self._state:
            self._arrived.append((receiver, message))
            self._in_flight -= 1
            self._state.notify_all()

    def close(self) -> None:
        """Déconnecte tous les agents et arrête la boucle asyncio."""
        async def stop_all() -> None:
            await asyncio.gather(*(a.stop() for a in self.agents.values()), return_exceptions=True)

        if self.loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(stop_all(), self.loop).result(15)
            finally:
                self.loop.call_soon_threadsafe(self.loop.stop)
                self._thread.join(5)
        self.agents.clear()
