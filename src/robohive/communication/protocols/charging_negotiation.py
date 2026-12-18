"""Négociation de créneau de recharge, côté robot (F7).

[Cours SMA — REQUEST / AGREE / REFUSE : « A peut proposer une alternative »]

    robot                                     station
      |--- REQUEST(batterie, cible) ----------->|
      |<-- AGREE(borne)  ou  AGREE(rang) -------|   place immédiate, ou rang dans la file
      |<-- REFUSE(autre station) ---------------|   file trop longue : essayer ailleurs
      |<-- INFORM(borne) -----------------------|   c'est ton tour
      |--- INFORM(libération) ----------------->|   je pars, la borne est libre
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from robohive.communication.acl import ACLMessage, Performative
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.agents.robot import RobotAgent

REPLY_TIMEOUT = 6    # pas d'attente d'une réponse avant de considérer le message perdu
QUEUE_TIMEOUT = 90   # pas d'attente dans une file avant de redemander confirmation
WAITING_WEIGHT = 60  # un robot déjà en attente « coûte » autant que 60 cases de trajet


@dataclass
class ChargeSession:
    """Avancement d'une demande de recharge. `phase` : demande, file, trajet ou charge."""

    target: float
    reason: str
    station: str = ""
    spot: Cell | None = None
    phase: str = "demande"
    since: int = 0
    refused: set[str] = field(default_factory=set)


def request_charge(robot: RobotAgent) -> None:
    """Demande une place à la station la plus intéressante (proche et peu chargée)."""
    engine, session = robot.model, robot.charge
    board = engine.inventory.station_status

    def cost(name: str) -> float:
        """Distance, augmentée de l'attente probable."""
        info = board[name]
        waiting = info["file"] + max(0, info["occupees"] - info["places"] + 1)
        return engine.layout.distance(robot.pos, info["cell"]) + WAITING_WEIGHT * waiting

    session.phase, session.since, session.spot = "demande", engine.tick, None
    candidates = [n for n, info in board.items() if info["en_service"] and n not in session.refused]
    if not candidates:
        session.refused.clear()  # tout le monde a refusé : nouvel essai au prochain délai
        session.station = min(board, key=cost)
        return
    session.station = min(candidates, key=cost)
    engine.send(Performative.REQUEST, robot.name, session.station, ontology="recharge",
                content={"batterie": round(robot.battery.soc, 1), "cible": session.target})


def handle_station_reply(robot: RobotAgent, message: ACLMessage) -> None:
    """Met à jour la session selon la réponse de la station."""
    session = robot.charge
    if session is None or message.sender != session.station:
        if message.performative is not Performative.REFUSE:
            release(robot, message.sender)  # réponse tardive d'une demande abandonnée : on rend la place
        return
    if message.performative is Performative.REFUSE:
        session.refused.add(message.sender)
        alternative = message.content.get("alternative")
        robot.model.log("recharge", f"{message.sender} refuse {robot.name} ({message.content['raison']})"
                        + (f" et propose {alternative}" if alternative else ""))
        request_charge(robot)
    elif spot := message.content.get("borne"):
        if session.phase != "charge":
            session.spot, session.phase, session.since = tuple(spot), "trajet", robot.model.tick
    else:
        session.phase, session.since = "file", robot.model.tick


def watch_timeouts(robot: RobotAgent) -> None:
    """Relance une demande restée sans réponse (message perdu ou station en panne)."""
    session, tick = robot.charge, robot.model.tick
    online = robot.model.inventory.station_status[session.station]["en_service"]
    waited = tick - session.since
    if session.phase == "demande" and waited > REPLY_TIMEOUT:
        session.refused.add(session.station)
        request_charge(robot)
    elif session.phase == "file" and (waited > QUEUE_TIMEOUT or not online):
        request_charge(robot)
    elif session.phase in ("trajet", "charge") and not online:
        session.refused.add(session.station)
        request_charge(robot)


def release(robot: RobotAgent, station: str) -> None:
    """Annonce à la station que la borne (ou la demande) est abandonnée."""
    robot.model.send(Performative.INFORM, robot.name, station, {"liberation": True}, ontology="recharge")
