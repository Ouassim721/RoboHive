"""Contract Net Protocol (A3) : l'appel d'offres entre agents.

[Cours SMA — protocoles de coopération, négociation un-à-plusieurs, engagements]
Référence : R. G. Smith, « The Contract Net Protocol », IEEE Trans. Computers, 1980 ; norme FIPA SC00029.

    initiateur                              participants (robots)
        |---- CFP(tâche) ------------------------->|   « qui peut faire ceci ? »
        |<--- PROPOSE(coût) / REFUSE(raison) ------|   chacun évalue avec SES croyances
        |---- ACCEPT_PROPOSAL / REJECT_PROPOSAL -->|   le moins coûteux gagne
        |<--- AGREE (engagement) / FAILURE --------|   le gagnant s'engage, ou se rétracte
        |<--- INFORM (terminé) / CANCEL (panne) ---|   fin, ou remise aux enchères

Les messages peuvent se perdre : chaque attente a donc un délai maximal, et la prise de tâche au tableau
noir est atomique. Aucune tâche n'est ainsi ni perdue ni exécutée deux fois.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from robohive.communication.acl import ACLMessage, Performative
from robohive.orders.orders import Task, TaskState

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


@dataclass
class Auction:
    """État d'un appel d'offres, conservé pour l'affichage après sa clôture."""

    id: str
    task_id: int
    label: str
    cell: tuple[int, int]
    opened: int
    closes: int
    invited: int
    bids: dict[str, float] = field(default_factory=dict)
    refusals: dict[str, str] = field(default_factory=dict)
    winner: str | None = None
    awarded_at: int | None = None
    status: str = "ouverte"

    def to_dict(self) -> dict:
        """Version pour les bulles d'enchères de l'interface (offres triées, la meilleure d'abord)."""
        return {"id": self.id, "task": self.task_id, "label": self.label, "cell": self.cell, "tick": self.opened,
                "bids": {r: round(c, 1) for r, c in sorted(self.bids.items(), key=lambda i: i[1])},
                "refusals": self.refusals, "winner": self.winner, "status": self.status}


class ContractNetInitiator:
    """Rôle d'initiateur. Il peut être tenu par le gestionnaire de commandes ou par un robot élu."""

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine
        self.auctions: dict[str, Auction] = {}
        self.recent: list[Auction] = []
        self.quiet_until = 0
        self._numbers = itertools.count(1)

    def handle(self, message: ACLMessage) -> None:
        """Traite une réponse de participant."""
        auction = self.auctions.get(message.conversation_id)
        if auction is None:
            return  # réponse arrivée après la clôture : le protocole l'ignore
        if message.performative is Performative.PROPOSE and auction.status == "ouverte":
            auction.bids[message.sender] = float(message.content["cout"])
        elif message.performative is Performative.REFUSE:
            auction.refusals[message.sender] = message.content.get("raison", "")
        elif message.performative is Performative.AGREE:
            self._close(auction, "attribuee")
        elif message.performative is Performative.FAILURE:
            self._close(auction, "echec")

    def step(self, identity: str, tasks: list[Task]) -> None:
        """Un pas d'initiateur : clore les enchères échues, puis en ouvrir de nouvelles."""
        self._award(identity)
        self._open(identity, tasks)

    def _award(self, identity: str) -> None:
        """Attribue les enchères arrivées à terme, meilleures offres d'abord.

        Un robot ne gagne qu'une tâche par tour : après une victoire, son coût pour les autres a changé.
        """
        engine, cfg = self.engine, self.engine.config.allocation
        tick = engine.tick
        ready = [a for a in self.auctions.values() if a.status == "ouverte"
                 and (tick >= a.closes or len(a.bids) + len(a.refusals) >= a.invited)]
        offers = []
        for auction in ready:
            task = engine.inventory.tasks.get(auction.task_id)
            if task is None or task.state is not TaskState.OPEN:
                self._close(auction, "annulee")
                continue
            bonus = cfg.urgency_weight * engine.urgency(task)
            offers += [(cost - bonus, robot, auction.id) for robot, cost in auction.bids.items()]
            if not auction.bids:
                self._close(auction, "sans_offre")
                self.quiet_until = tick + 4  # tout le monde est occupé : inutile d'insister aussitôt
        winners: set[str] = set()
        for _, robot, auction_id in sorted(offers):
            auction = self.auctions[auction_id]
            if auction.status != "ouverte" or robot in winners:
                continue
            winners.add(robot)
            auction.winner, auction.awarded_at, auction.status = robot, tick, "accordee"
            for bidder in auction.bids:
                verdict = Performative.ACCEPT_PROPOSAL if bidder == robot else Performative.REJECT_PROPOSAL
                engine.send(verdict, identity, bidder, {"tache": auction.task_id}, conversation=auction.id)
        for auction in ready:
            if auction.status == "ouverte":
                self._close(auction, "reportee")  # tous ses candidats ont gagné ailleurs
        for auction in list(self.auctions.values()):
            # Pas de confirmation : ACCEPT ou AGREE perdu. La tâche, si elle est libre, sera reproposée.
            if auction.status == "accordee" and tick - auction.awarded_at > cfg.confirm_timeout_ticks:
                self._close(auction, "sans_confirmation")

    def _open(self, identity: str, tasks: list[Task]) -> None:
        """Lance les appels d'offres des tâches les plus urgentes."""
        engine, cfg = self.engine, self.engine.config.allocation
        if engine.tick < self.quiet_until or not tasks:
            return
        running = {a.task_id for a in self.auctions.values()}
        slots = max(0, cfg.max_parallel_cfp - len(self.auctions))
        candidates = sorted((t for t in tasks if t.id not in running), key=engine.urgency, reverse=True)
        robots = list(engine.robots)
        for task in candidates[:slots]:
            auction = Auction(f"cnp-{next(self._numbers)}", task.id, task.label(), task.first_cell, engine.tick,
                              engine.tick + cfg.bid_window_ticks, len(robots))
            self.auctions[auction.id] = auction
            for robot in robots:
                engine.send(Performative.CFP, identity, robot, {"tache": task.id, "type": task.kind.value},
                            conversation=auction.id)

    def _close(self, auction: Auction, status: str) -> None:
        """Termine une enchère et la garde quelque temps pour l'interface."""
        auction.status = status
        self.auctions.pop(auction.id, None)
        if status != "sans_offre":
            self.recent = [*self.recent[-29:], auction]
        if status == "attribuee":
            self.engine.metrics.count("encheres_conclues")
