"""Station de recharge : agent réactif doté d'une file d'attente (F7).

[Cours SMA — agent réactif + planification simple] Elle répond aux `REQUEST` par `AGREE` ou `REFUSE`. Elle
perçoit aussi l'état réel de ses bornes : même si un message de libération se perd, une borne vide est
reconnue comme libre.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.communication.acl import ACLMessage, Performative
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine

ARRIVAL_TIMEOUT = 240  # pas laissés à un robot pour rejoindre la borne qui lui est promise


class ChargingStationAgent(mesa.Agent):
    """Attribue ses bornes, par ordre d'urgence (batterie la plus basse d'abord)."""

    def __init__(self, model: WarehouseEngine, number: int, spots: list[Cell], max_queue: int = 4) -> None:
        super().__init__(model)
        self.name = f"station {chr(64 + number)}"
        self.spots, self.max_queue = spots, max_queue
        self.assigned: dict[Cell, tuple[str, int, bool]] = {}  # borne -> (robot, depuis, déjà arrivé)
        self.queue: list[tuple[float, int, str]] = []  # (batterie, instant d'arrivée, robot)
        self.online = True
        self.publish()

    def publish(self) -> None:
        """Affiche son état au tableau noir : les robots choisissent ainsi la station la moins chargée."""
        self.model.inventory.station_status[self.name] = {
            "cell": self.spots[0], "places": len(self.spots), "occupees": len(self.assigned),
            "file": len(self.queue), "en_service": self.online,
            "robots": [r for r, _, _ in self.assigned.values()], "attente": [r for _, _, r in self.queue]}

    def step(self) -> None:
        """Lit les demandes, constate les bornes libérées, sert la file."""
        messages = self.model.bus.receive(self.name)
        if self.online:
            for message in messages:
                if message.performative is Performative.REQUEST:
                    self._answer(message)
                elif message.content.get("liberation"):
                    self._forget(message.sender)
            self._check_spots()
            self._serve_queue()
        self.publish()

    def _forget(self, robot: str) -> None:
        """Retire un robot des bornes et de la file."""
        self.assigned = {s: a for s, a in self.assigned.items() if a[0] != robot}
        self.queue = [q for q in self.queue if q[2] != robot]

    def _answer(self, message: ACLMessage) -> None:
        """AGREE avec une borne, AGREE avec un rang, ou REFUSE en proposant une autre station."""
        self._forget(message.sender)
        free = [s for s in self.spots if s not in self.assigned]
        if free and not self.queue:
            self.assigned[free[0]] = (message.sender, self.model.tick, False)
            self.model.send_reply(message, Performative.AGREE, borne=list(free[0]))
        elif len(self.queue) < self.max_queue:
            self.queue.append((message.content["batterie"], self.model.tick, message.sender))
            self.model.send_reply(message, Performative.AGREE, rang=len(self.queue))
        else:
            others = [(info["file"], name) for name, info in self.model.inventory.station_status.items()
                      if name != self.name and info["en_service"]]
            self.model.send_reply(message, Performative.REFUSE, raison="file complète",
                                  alternative=min(others)[1] if others else None)

    def _check_spots(self) -> None:
        """Perception directe : borne quittée sans prévenir, ou robot promis qui n'arrive jamais."""
        positions = {r.name: r.pos for r in self.model.robots.values()}
        for spot, (robot, since, arrived) in list(self.assigned.items()):
            present = positions.get(robot) == spot
            if present and not arrived:
                self.assigned[spot] = (robot, since, True)
            elif not present and (arrived or self.model.tick - since > ARRIVAL_TIMEOUT):
                del self.assigned[spot]

    def _serve_queue(self) -> None:
        """Donne chaque borne libre au robot le plus déchargé de la file."""
        for spot in self.spots:
            if spot not in self.assigned and self.queue:
                self.queue.sort()
                robot = self.queue.pop(0)[2]
                self.assigned[spot] = (robot, self.model.tick, False)
                self.model.send(Performative.INFORM, self.name, robot, {"borne": list(spot)}, ontology="recharge")

    def set_online(self, online: bool) -> None:
        """Panne ou remise en service. En panne, la station ne répond plus et oublie sa file."""
        self.online = online
        if not online:
            self.assigned, self.queue = {}, []
        self.publish()
