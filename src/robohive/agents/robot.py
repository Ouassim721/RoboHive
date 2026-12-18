"""Robot autonome (AMR) : l'agent central du projet (F3).

[Cours SMA — agent hybride = réactif + cognitif ; BODY + MIND ; autonomie, proactivité, socialité]

- **Couche cognitive (BDI simplifié)** : `perceive` met à jour les croyances (Beliefs), `deliberate` choisit
  parmi les désirs (Desires) l'intention courante (Intention), `act` la réalise.
- **Couche réactive** : `SafetyLayer` peut toujours bloquer un déplacement ; elle prime sur l'intention.
- **Dimension sociale** : le robot répond aux appels d'offres, négocie sa recharge et les passages.

À l'inverse d'une étagère (objet passif), un robot agit sans qu'on le lui demande : il décide par exemple
d'aller se recharger avant un pic de commandes.
"""

from __future__ import annotations

from collections import deque
from enum import Enum
from typing import TYPE_CHECKING

from robohive.agents.carrier import Carrier
from robohive.communication.acl import ACLMessage, Performative
from robohive.communication.protocols import charging_negotiation as charging
from robohive.communication.protocols import conflict_negotiation as conflict
from robohive.energy.battery import Battery
from robohive.energy.tariffs import price
from robohive.orders.orders import Task, TaskKind
from robohive.warehouse.layout import UNREACHABLE, Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine

NEVER = 10**9


class RobotState(str, Enum):
    """États visibles dans l'interface (un état = une couleur)."""

    IDLE = "IDLE"
    MOVING_TO_PICK = "MOVING_TO_PICK"
    PICKING = "PICKING"
    CARRYING = "CARRYING"
    DROPPING = "DROPPING"
    UNLOADING_TRUCK = "UNLOADING_TRUCK"
    PUTTING_AWAY = "PUTTING_AWAY"
    GOING_TO_CHARGE = "GOING_TO_CHARGE"
    WAITING_CHARGER = "WAITING_CHARGER"
    CHARGING = "CHARGING"
    BROKEN = "BROKEN"
    YIELDING = "YIELDING"


class RobotAgent(Carrier):
    """Robot mobile autonome : il perçoit, délibère, négocie et agit."""

    is_human = False

    def __init__(self, model: WarehouseEngine, number: int, cell: Cell, soc: float) -> None:
        super().__init__(model, f"R{number:02d}", cell)
        self.number = number
        self.battery = Battery(model.config.battery, soc)
        self.state = RobotState.IDLE
        self.beliefs: dict = {}
        self.desires: list[str] = []
        self.intention = "Je démarre"
        self.charge: charging.ChargeSession | None = None
        self.parking: Cell | None = None
        self.yield_cell: Cell | None = None
        self.yield_until = 0
        self.stalled = 0  # pas consécutifs sans avancer alors qu'un but est fixé
        self.next_negotiation = 0
        self.next_decision = 0
        self.broken_reason: str | None = None
        self.safety = ""  # motif du dernier ralentissement près d'un humain
        self.moved = False
        self.soc_history: deque[tuple[int, float]] = deque(maxlen=240)
        self.busy_ticks = self.charge_ticks = self.wait_charger_ticks = self.broken_ticks = 0

    # --- Propriétés utiles aux autres modules ---------------------------------------------------------
    @property
    def broken(self) -> bool:
        """Vrai si le robot est immobilisé (panne ou batterie à plat)."""
        return self.broken_reason is not None

    @property
    def working(self) -> bool:
        """Vrai si le robot est en train de manipuler (il ne peut pas céder sa place)."""
        return self.at_stop and self.yield_cell is None and not self.broken

    @property
    def goal(self) -> Cell | None:
        """Case que le robot cherche à atteindre, selon son intention courante."""
        if self.broken:
            return None
        if self.yield_cell is not None:
            return self.yield_cell
        if self.charge and self.charge.phase in ("trajet", "charge"):
            return self.charge.spot
        if self.task:
            return self.stop.cell
        return self.parking

    @property
    def available(self) -> bool:
        """Opérationnel et hors recharge : compte dans la jauge de disponibilité."""
        return not self.broken and self.charge is None

    def busy_until(self) -> int:
        """Instant avant lequel le robot ne quittera pas sa case (utile aux autres planificateurs)."""
        if self.goal is None or self.pos != self.goal:
            return self.model.tick
        if self.working:
            return self.model.tick + (self.work_left or self.stop.duration) + 1
        return NEVER

    # --- Cycle de l'agent -----------------------------------------------------------------------------
    def step(self) -> None:
        """Phase de décision d'un pas : percevoir, communiquer, délibérer."""
        if self.battery.empty and not self.broken:
            self.break_down("batterie à plat")
        self.perceive()
        self.handle_messages()
        if not self.broken:
            self.deliberate()
        self._publish()

    def perceive(self) -> None:
        """Beliefs : capteurs locaux (cases voisines) et informations lues au tableau noir."""
        around = self.model.grid.get_neighbors(self.pos, moore=True, include_center=False, radius=1)
        self.beliefs = {
            "batterie": round(self.battery.soc, 1),
            "robots_voisins": [a.name for a in around if isinstance(a, RobotAgent)],
            "humains_proches": [a.name for a in around if getattr(a, "is_human", False)],
            "taches_ouvertes": self.model.open_count,
        }

    def deliberate(self) -> None:
        """Desires -> Intention. Ordre des désirs : survivre, tenir ses engagements, se préparer."""
        tick = self.model.tick
        if self.yield_cell is not None and tick >= self.yield_until:
            self.yield_cell = None
        critical = self.battery.soc <= self.model.config.battery.critical
        if critical and self.charge is None and not self.working:
            self._emergency_charge()
        if self.charge:
            charging.watch_timeouts(self)
        elif self.task is None:
            if tick >= self.next_decision or self.queue:
                self.next_decision = tick + 4
                self._decide_energy()
            if self.charge is None:
                self.start_next()
        waiting_for_spot = self.charge is not None and self.charge.phase in ("demande", "file")
        if self.task is None and (self.charge is None or waiting_for_spot):
            self._choose_parking()
        else:
            self.parking = None
        self._update_state()

    def _decide_energy(self) -> None:
        """Proactivité : la politique d'énergie choisit entre travailler, charger et attendre."""
        decision = self.model.energy_policy.decide(self.battery.soc, self.model.energy_context(self))
        if decision.action == "charge":
            self._start_charge(decision.target, decision.reason)

    def _start_charge(self, target: float, reason: str) -> None:
        """Adopte l'intention de se recharger ; les tâches en file sont rendues aux autres."""
        released, self.queue = self.queue, []
        for task in released:
            self.model.release_task(task, self.name, "part se recharger")
        self.charge = charging.ChargeSession(target, reason)
        self.model.log("recharge", f"{self.name} va se recharger à {self.battery.soc:.0f} % : {reason}")
        charging.request_charge(self)

    def _emergency_charge(self) -> None:
        """Batterie critique : le robot rompt son engagement (CANCEL) plutôt que de tomber à plat."""
        needed = self.remaining_cells()[0] * 2 * self.battery.config.drain_loaded
        if self.task and self.cargo.loaded and needed < self.battery.soc - 2:
            return  # il a encore de quoi terminer sa livraison
        self.drop_everything("batterie critique")
        self._start_charge(60.0, "batterie critique")

    def _choose_parking(self) -> None:
        """Robot libre : il se gare pour ne jamais encombrer une allée."""
        layout = self.model.layout
        if layout.char(self.pos) == "K":
            self.parking = self.pos
            return
        others = [r for r in self.model.robots.values() if r is not self]
        taken = {r.parking for r in others if r.parking} | {r.pos for r in others}
        if self.parking is None or self.parking in taken:
            free = [c for c in layout.cells["K"] if c not in taken]
            self.parking = min(free, key=lambda c: layout.distance(self.pos, c), default=None)

    # --- Action physique (après les déplacements) -------------------------------------------------------
    def act(self) -> None:
        """Travaille ou se recharge sur place, puis paie la consommation du pas."""
        if self.broken:
            self.broken_ticks += 1
            return
        if self.charge and self.charge.phase in ("trajet", "charge") and self.pos == self.charge.spot:
            self._charge_step()
            return
        working = self.task is not None and self.working
        loaded = self.cargo.loaded
        if self.task:
            self.busy_ticks += 1
        elif self.charge and self.charge.phase == "file":
            self.wait_charger_ticks += 1
        if working:
            self.work()
        self.battery.drain(self.moved, loaded, working)
        self._remember_soc()

    def _remember_soc(self) -> None:
        """Garde un point de batterie toutes les deux minutes pour le graphique de la fiche robot."""
        if self.model.tick % 12 == 0:
            self.soc_history.append((self.model.tick, round(self.battery.soc, 1)))

    def _charge_step(self) -> None:
        """Un pas de recharge : énergie reçue, coût, puis question « dois-je rester branché ? »."""
        session, model = self.charge, self.model
        session.phase = "charge"
        self.charge_ticks += 1
        energy = self.battery.charge()
        model.metrics.energy(energy, energy * price(model.clock.hour, model.config.energy))
        self._remember_soc()
        if model.tick % 6 == 0 and not model.energy_policy.keep_charging(
                self.battery.soc, session.target, model.energy_context(self)):
            charging.release(self, session.station)
            model.log("recharge", f"{self.name} quitte la borne à {self.battery.soc:.0f} %")
            self.charge = None
            self.next_decision = model.tick + 12

    def break_down(self, reason: str) -> None:
        """Tombe en panne : annule ses engagements et alerte les techniciens."""
        model = self.model
        self.broken_reason = reason
        self.yield_cell = None
        if self.charge:
            charging.release(self, self.charge.station)
            self.charge = None
        self.drop_everything(reason)
        self.state = RobotState.BROKEN
        self.intention = f"En panne ({reason}), j'attends un technicien"
        model.metrics.count("robots_a_plat" if "plat" in reason else "pannes_robot")
        place = model.layout.location_name(self.pos)
        model.log("panne", f"{self.name} immobilisé, {place} : {reason}", robot=self.name)
        for technician in model.technicians:
            model.send(Performative.INFORM, self.name, technician.name, ontology="maintenance",
                       content={"panne": reason, "cell": list(self.pos)})

    def repair(self, boost_soc: float) -> None:
        """Remise en service par un technicien, avec une charge minimale."""
        self.broken_reason = None
        self.battery.soc = max(self.battery.soc, boost_soc)
        self.stalled = 0
        self._update_state()

    # --- Communication --------------------------------------------------------------------------------
    def handle_messages(self) -> None:
        """Aiguille chaque message reçu selon son ontologie."""
        for message in self.model.bus.receive(self.name):
            if self.broken:
                if message.performative in (Performative.CFP, Performative.REQUEST):
                    self.model.send_reply(message, Performative.REFUSE, raison="en panne")
            elif message.ontology == "allocation":
                self._handle_allocation(message)
            elif message.ontology == "recharge":
                charging.handle_station_reply(self, message)
            elif message.ontology == "conflit":
                if message.performative is Performative.PROPOSE:
                    conflict.answer_yield(self, message)
                else:
                    conflict.handle_yield_reply(self, message)

    def _handle_allocation(self, message: ACLMessage) -> None:
        """Participant du Contract Net (CFP, ACCEPT) ou exécutant d'un ordre central (REQUEST)."""
        model = self.model
        task = model.inventory.tasks.get(message.content.get("tache"))
        if message.performative is Performative.CFP:
            if task is None:
                return
            cost, reason = self.estimate(task)
            if reason:
                model.send_reply(message, Performative.REFUSE, raison=reason)
            else:
                model.send_reply(message, Performative.PROPOSE, cout=round(cost, 1), batterie=round(self.battery.soc))
        elif message.performative in (Performative.ACCEPT_PROPOSAL, Performative.REQUEST):
            won = message.performative is Performative.ACCEPT_PROPOSAL
            reason = "tâche disparue" if task is None else self.refusal_reason(task)
            if reason or model.inventory.claim(task.id, self.name, model.tick) is None:
                model.send_reply(message, Performative.FAILURE if won else Performative.REFUSE,
                                 raison=reason or "déjà prise")
                return
            self.commit(task)
            model.send_reply(message, Performative.AGREE, tache=task.id)

    def commit(self, task: Task) -> None:
        """[Cours SMA — COMMIT : intention ferme et obligation] S'engage sur une tâche."""
        self.queue.append(task)
        self.model.on_assigned(task, self.name)

    def report_done(self, task: Task) -> None:
        """INFORM de fin de tâche : l'engagement est tenu."""
        self.model.send(Performative.INFORM, self.name, self.model.initiator, {"terminee": task.id})

    def refusal_reason(self, task: Task) -> str:
        """Raison de refuser une tâche, ou chaîne vide si elle est acceptable."""
        fleet = self.model.config.fleet
        if self.broken:
            return "en panne"
        if self.charge:
            return "en recharge"
        limit = fleet.queue_length if self.model.allocator.allows_queue else 0
        if len(self.queue) + (self.task is not None) > limit:
            return "déjà occupé"
        if task.kind is TaskKind.PICK and sum(s.units for s in task.stops) > fleet.capacity_units:
            return "charge trop lourde"
        if self.battery.soc - self._consumption(task) < self.model.config.battery.critical:
            return "batterie insuffisante"
        return ""

    def _consumption(self, task: Task) -> float:
        """Batterie nécessaire pour finir ses tâches puis celle-ci (estimation prudente : trajet chargé)."""
        cells, end = self.remaining_cells()
        total = cells + self.model.layout.distance(end, task.first_cell) + 1.6 * self.route_length(task)
        return total * self.battery.config.drain_loaded

    def route_length(self, task: Task) -> int:
        """Longueur du parcours entre la première et la dernière étape."""
        cells = [s.cell for s in task.stops]
        return sum(self.model.layout.distance(a, b) for a, b in zip(cells, cells[1:], strict=False))

    def estimate(self, task: Task) -> tuple[float, str]:
        """Coût proposé dans une enchère, en pas, et raison de refus éventuelle.

        coût = file de tâches + trajet jusqu'à la tâche + pénalité de batterie
        La pénalité croît quand le niveau baisse : un robot peu chargé laisse la place aux autres.
        La compatibilité de charge (poids, capacité) est vérifiée avant, dans `refusal_reason`.
        """
        if reason := self.refusal_reason(task):
            return 0.0, reason
        waiting, end = self.remaining_cells()
        travel = self.model.layout.distance(end, task.first_cell)
        if travel >= UNREACHABLE:
            return 0.0, "inaccessible"
        battery = self.model.config.allocation.battery_weight * max(0.0, 45.0 - self.battery.soc)
        return 1.3 * waiting + travel + battery, ""

    def _publish(self) -> None:
        """Écrit son état au tableau noir, et l'envoie au superviseur si le pilotage est centralisé."""
        model, cfg = self.model, self.model.config.allocation
        free = self.available and self.task is None and not self.queue
        status = {"cell": self.pos, "soc": round(self.battery.soc, 1), "state": self.state.value, "libre": free}
        model.inventory.robot_status[self.name] = status
        if model.allocator.centralized and model.tick % cfg.cycle_ticks == 0:
            model.send(Performative.INFORM, self.name, model.supervisor.name, status | {"cell": list(self.pos)},
                       ontology="flotte")

    # --- Explicabilité ----------------------------------------------------------------------------------
    def _update_state(self) -> None:
        """Déduit l'état visible et la phrase d'intention de la situation courante."""
        if self.yield_cell is not None:
            self.state, self.intention = RobotState.YIELDING, "Je cède le passage"
        elif self.charge:
            self._describe_charge()
        elif self.task:
            self._describe_task()
        else:
            self.state = RobotState.IDLE
            parked = self.pos == self.parking
            self.intention = "Libre, j'attends une mission" if parked else "Libre, je vais me garer"
        options = (("rester opérationnel (batterie)", self.battery.soc < 30 or self.charge is not None),
                   ("honorer mes engagements", self.task is not None),
                   ("gagner de nouvelles missions", self.charge is None and not self.queue),
                   ("ne gêner personne", True))
        self.desires = [label for label, active in options if active]

    def _describe_charge(self) -> None:
        """État et phrase pendant une recharge."""
        session = self.charge
        if session.phase == "charge":
            left = self.battery.ticks_to(session.target) * self.model.config.tick_seconds / 60
            self.state = RobotState.CHARGING
            self.intention = f"En charge : {self.battery.soc:.0f} % vers {session.target:.0f} % ({left:.0f} min)"
        elif session.phase == "trajet":
            self.state = RobotState.GOING_TO_CHARGE
            self.intention = f"Je vais à la {session.station} : {session.reason}"
        else:
            self.state = RobotState.WAITING_CHARGER
            self.intention = f"J'attends une borne à la {session.station}"

    def _eta(self) -> str:
        """Délai d'arrivée en clair (un robot chargé met deux fois plus de temps)."""
        if self.at_stop:
            return ""
        cells = self.model.layout.distance(self.pos, self.stop.cell) * (2 if self.cargo.loaded else 1)
        seconds = cells * self.model.config.tick_seconds
        return f", arrivée dans {seconds / 60:.0f} min" if seconds >= 60 else ", j'arrive"

    def _describe_task(self) -> None:
        """État et phrase pendant une tâche."""
        stop, task, here = self.stop, self.task, self.at_stop
        place = self.model.layout.location_name(stop.cell)
        orders = ", ".join(f"#{o}" for o in task.orders[:3])
        S = RobotState
        if stop.action == "pick":
            name, shelf = self.model.catalog[stop.sku].name, self.model.inventory.by_sku[stop.sku].spot.id
            verb = "Je prends" if here else f"Je vais en {shelf} chercher"
            self.state = S.PICKING if here else S.CARRYING if self.cargo.loaded else S.MOVING_TO_PICK
            self.intention = f"{verb} {stop.units} × {name} pour la commande #{stop.ref}{self._eta()}"
            return
        shelf = self.model.inventory.by_sku[stop.sku].spot.id if stop.sku is not None else place
        texts = {
            "pack": (S.DROPPING if here else S.CARRYING, f"J'apporte {orders} à l'{place}"),
            "unload": (S.UNLOADING_TRUCK, f"Je décharge le camion au {place}"),
            "deposit": (S.UNLOADING_TRUCK, f"Je dépose la palette en {place}"),
            "take": (S.PUTTING_AWAY, f"Je vais prendre la palette {task.pallet}"),
            "store": (S.PUTTING_AWAY, f"Je range la palette {task.pallet} en {shelf}"),
            "inspect": (S.PUTTING_AWAY, f"J'apporte la palette {task.pallet} au contrôle qualité"),
            "collect": (S.PICKING if here else S.MOVING_TO_PICK, f"Je vais chercher les colis {orders}"),
            "load": (S.DROPPING if here else S.CARRYING, f"Je charge les colis {orders} au {place}"),
        }
        self.state, text = texts[stop.action]
        self.intention = text + self._eta()
