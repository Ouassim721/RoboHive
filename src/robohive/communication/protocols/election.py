"""Élection d'un nouvel initiateur quand le serveur se tait (D5, F13).

[Cours Architectures — P2P : « pas de panne centrale »] Variante simplifiée de l'algorithme du tyran
(*bully*, Garcia-Molina, 1982) : le robot opérationnel de plus petit numéro prend le rôle et l'annonce à
ses pairs par `INFORM`. Le silence est détecté sans serveur, car l'initiateur écrit un signe de vie au
tableau noir à chaque pas.

Limite assumée : le tableau noir (stock, tâches) est supposé répliqué et reste lisible.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.communication.acl import Performative

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


def watch_initiator(engine: WarehouseEngine) -> None:
    """Rend le rôle au serveur s'il est revenu ; sinon élit un robot après un trop long silence."""
    if not engine.central_down:
        if engine.initiator != "commandes":
            engine.initiator = "commandes"
            engine.log("serveur", "Le gestionnaire de commandes reprend son rôle d'initiateur")
        return
    if engine.allocator.centralized:
        return  # en mode client-serveur, personne ne peut remplacer le superviseur
    if engine.tick - engine.heartbeat <= engine.config.allocation.election_silence_ticks:
        return
    candidates = [r for r in engine.robots.values() if not r.broken]
    if not candidates:
        return
    chosen = min(candidates, key=lambda r: r.number)
    engine.initiator = f"initiateur@{chosen.name}"
    engine.bus.register(engine.initiator)
    engine.heartbeat = engine.tick
    for robot in candidates:
        if robot is not chosen:
            engine.send(Performative.INFORM, chosen.name, robot.name, {"initiateur": chosen.name}, ontology="election")
    engine.metrics.count("elections")
    engine.log("serveur", f"Serveur muet : {chosen.name} est élu initiateur des enchères", robot=chosen.name)
