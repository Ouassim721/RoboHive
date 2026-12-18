"""Négociation locale des conflits de passage (P2).

[Cours SMA — négociation coopérative un-à-un ; cours Architectures — exemple des feux de circulation :
PROPOSE -> ACCEPT_PROPOSAL ou REFUSE]

Un robot arrêté par un autre lui propose de céder le passage, en donnant sa priorité. L'autre compare :
- il est inactif ou moins prioritaire : il accepte et se range ;
- il est plus prioritaire : il refuse, et c'est le demandeur qui se range ;
- il travaille sur place : il refuse en indiquant combien de temps il en a encore.
"""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from robohive.communication.acl import ACLMessage, Performative
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.agents.robot import RobotAgent

COOLDOWN = 10       # pas entre deux demandes du même robot
SEARCH_DEPTH = 14   # distance maximale d'une case de refuge


def passing_priority(robot: RobotAgent) -> float:
    """Priorité de passage : commande urgente, robot chargé, batterie basse, longue attente.

    Le numéro du robot départage les égalités : sans cela, deux robots pourraient céder à l'infini.
    """
    score = robot.task.priority if robot.task else 0.0
    score += 1.0 if robot.cargo.loaded else 0.0
    score += 1.5 if robot.battery.soc < 20 else 0.0
    score += min(2.0, robot.stalled / 30)
    return round(score + robot.number * 1e-4, 4)


def propose_yield(robot: RobotAgent, other: RobotAgent) -> None:
    """Le robot bloqué propose à l'autre de lui céder le passage."""
    engine = robot.model
    if engine.tick < robot.next_negotiation:
        return
    robot.next_negotiation = engine.tick + COOLDOWN
    engine.send(Performative.PROPOSE, robot.name, other.name, ontology="conflit",
                content={"action": "céder le passage", "priorite": passing_priority(robot)})
    engine.traffic.note_negotiation(robot.name, other.name, "demande le passage")
    engine.metrics.count("negociations")


def answer_yield(robot: RobotAgent, message: ACLMessage) -> None:
    """Le robot sollicité compare les priorités et répond."""
    engine, requester = robot.model, robot.model.robots.get(message.sender)
    if requester is None:
        return
    if robot.working:
        left = robot.work_left or 1
        engine.send_reply(message, Performative.REFUSE, raison=f"je travaille encore {left} pas")
        return
    mine, theirs = passing_priority(robot), float(message.content["priorite"])
    free = robot.task is None and robot.charge is None
    if (free or theirs > mine) and step_aside(robot, requester):
        engine.send_reply(message, Performative.ACCEPT_PROPOSAL, priorite=mine)
        engine.traffic.note_negotiation(robot.name, requester.name, "cède le passage")
        why = "il est inactif" if free else f"priorité {mine:.1f} contre {theirs:.1f}".replace(".", ",")
        engine.log("conflit", f"{robot.name} cède le passage à {requester.name} ({why})")
    else:
        engine.send_reply(message, Performative.REJECT_PROPOSAL, priorite=mine)


def handle_yield_reply(robot: RobotAgent, message: ACLMessage) -> None:
    """Refus motivé par une priorité supérieure : c'est au demandeur de se ranger."""
    other = robot.model.robots.get(message.sender)
    if message.performative is Performative.REJECT_PROPOSAL and other and robot.stalled > 0:
        if step_aside(robot, other):
            robot.model.traffic.note_negotiation(robot.name, other.name, "se range")


def step_aside(robot: RobotAgent, requester: RobotAgent) -> bool:
    """Cherche la case libre la plus proche hors du trajet du demandeur et y envoie le robot."""
    engine = robot.model
    refuge = find_refuge(robot, requester)
    if refuge is None:
        return False
    robot.yield_cell = refuge
    travel = abs(robot.pos[0] - refuge[0]) + abs(robot.pos[1] - refuge[1])
    robot.yield_until = engine.tick + engine.config.planning.yield_ticks + 2 * travel
    return True


def find_refuge(robot: RobotAgent, requester: RobotAgent) -> Cell | None:
    """Parcours en largeur des allées libres. Reculer dans un sens unique est permis ici, au pas."""
    engine = robot.model
    avoid = set(engine.traffic.static_path(requester, 18)) | {requester.pos}
    others = [r for r in engine.robots.values() if r is not robot]
    occupied = {r.pos for r in others} | {r.yield_cell for r in others if r.yield_cell} | engine.traffic.blocked
    queue, seen = deque([(robot.pos, 0)]), {robot.pos}
    while queue:
        cell, depth = queue.popleft()
        if cell != robot.pos and cell not in avoid:
            return cell
        if depth >= SEARCH_DEPTH:
            continue
        for target in engine.traffic.relaxed_neighbors(cell):
            if target not in seen and target not in occupied and engine.layout.is_floor(target):
                seen.add(target)
                queue.append((target, depth + 1))
    return None
