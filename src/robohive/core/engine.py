"""Moteur de simulation : le modèle Mesa qui contient tout l'entrepôt.

[Cours Architectures — Mesa : « on lance la simulation pas à pas (model.step()) et on observe l'effet de
masse »] À chaque pas, dans cet ordre :

1. livraison des messages ; événements du scénario ; arrivée des commandes ;
2. **décision** : camions, quais, inventaire, gestionnaire de commandes, superviseur, stations, robots ;
3. **mouvement** : humains d'abord (prioritaires), puis robots, filtrés par la couche de sécurité ;
4. **action** : gestes, recharge, emballage ; mesure des indicateurs.

Décider avant de bouger garantit que tous les robots raisonnent sur la même image du monde.
"""

from __future__ import annotations

import math
from itertools import permutations
from typing import Any

import mesa
import numpy as np

from robohive.agents.charging_station import ChargingStationAgent
from robohive.agents.dock_manager import DockManagerAgent
from robohive.agents.fleet_supervisor import FleetSupervisorAgent
from robohive.agents.humans.picker import HumanPickerAgent
from robohive.agents.humans.quality import QualityOperatorAgent
from robohive.agents.humans.station_operator import StationOperatorAgent
from robohive.agents.humans.supervisor import SupervisorAgent
from robohive.agents.humans.technician import TechnicianAgent
from robohive.agents.inventory_agent import InventoryAgent
from robohive.agents.order_manager import OrderManagerAgent
from robohive.agents.packing_station import PackingStation
from robohive.agents.robot import RobotAgent
from robohive.allocation.factory import make_allocator
from robohive.communication.acl import ACLMessage, Performative
from robohive.communication.bus import LocalBus, MessageBus
from robohive.communication.network import NetworkModel
from robohive.communication.protocols.election import watch_initiator
from robohive.core.clock import Clock
from robohive.core.config import SimConfig
from robohive.core.events import EventLog
from robohive.core.operations import Operations
from robohive.core.scenario import ScenarioPlayer
from robohive.energy.policies import EnergyContext, make_energy_policy
from robohive.energy.tariffs import is_offpeak
from robohive.learning.forecasting.service import ForecastService
from robohive.learning.slotting.assign import assign_skus
from robohive.learning.vision.classifier_service import VisionService
from robohive.metrics.kpis import Metrics
from robohive.orders.catalog import build_catalog
from robohive.orders.generator import OrderGenerator
from robohive.orders.orders import Order, OrderStatus, Stop, Task, TaskKind, TaskState
from robohive.planning.traffic import TrafficController
from robohive.warehouse.inventory import Inventory
from robohive.warehouse.layout import Cell, load_layout


class WarehouseEngine(mesa.Model):
    """Entrepôt complet : environnement, agents, protocoles et mesures."""

    def __init__(self, config: SimConfig) -> None:
        super().__init__(seed=config.seed)
        self.config = config
        self.rng = np.random.default_rng([config.seed, 1])
        self.rng_trucks = np.random.default_rng([config.seed, 303])  # camions : indépendants de la stratégie
        self.layout = load_layout(config.layout)
        self.clock = Clock(config.start_hour, config.tick_seconds)
        self.grid = mesa.space.MultiGrid(self.layout.width, self.layout.height, torus=False)
        self.catalog = build_catalog(tuple(s.category for s in self.layout.shelves))
        self.events = EventLog()
        self.metrics = Metrics(self)
        self.operations = Operations(self)
        stock_rng = np.random.default_rng([config.seed, 404])
        assignment = assign_skus(config.slotting, self.layout, self.catalog, stock_rng)
        self.inventory = Inventory(self.layout, self.catalog, assignment, 80, config.initial_fill, stock_rng)
        self.generator = OrderGenerator(config, self.catalog, len(self.layout.cells["X"]))
        self.forecast = ForecastService(config, self.generator)
        self.vision = VisionService(config.vision, self.catalog, config.seed)
        self.energy_policy = make_energy_policy(config.energy)
        self.bus: MessageBus = self._make_bus()
        self.traffic = TrafficController(self)
        self.allocator = make_allocator(config.allocation.strategy, self)
        self.central_down = False
        self.initiator = "commandes"
        self.heartbeat = 0
        self.open_count = 0
        self.quality_queue: list[int] = []
        self._next_order = 1
        self._shared_context: dict[str, Any] = {}
        self._create_agents()
        self.scenario = ScenarioPlayer(self)
        self.end_tick = self.clock.ticks(config.duration_hours * 60)

    # --- Construction -----------------------------------------------------------------------------------
    def _make_bus(self) -> MessageBus:
        """Choisit le transport des messages : mémoire ou agents SPADE."""
        network = NetworkModel(self.config.network, self.config.seed)
        if self.config.bus == "spade":
            from robohive.communication.spade_bus import SpadeBus

            return SpadeBus(network)
        return LocalBus(network)

    def _create_agents(self) -> None:
        """Crée tous les agents et leurs boîtes aux lettres."""
        layout, humans, mode = self.layout, self.config.humans, self.config.mode
        self.inventory_agent = InventoryAgent(self)
        self.order_manager = OrderManagerAgent(self)
        self.supervisor = FleetSupervisorAgent(self)
        self.dock_manager = DockManagerAgent(self)
        spots = layout.cells["C"]
        wanted = self.config.fleet.n_chargers or len(spots)
        if wanted > len(spots):
            raise ValueError(f"Le plan « {self.config.layout} » n'a que {len(spots)} places de recharge")
        spots = spots[:wanted]
        self.stations = [ChargingStationAgent(self, i // 2 + 1, spots[i:i + 2]) for i in range(0, len(spots), 2)]
        entries, seats, exits = layout.cells["P"], layout.cells["o"], layout.cells["O"]
        self.packing_stations = [PackingStation(self, i, entries[i], seats[i], exits[i]) for i in range(len(entries))]

        rest = layout.cells.get("H") or layout.cells["M"]
        benches = layout.cells["M"]
        self.technicians = [TechnicianAgent(self, i, benches[i % len(benches)]) for i in range(humans.n_technicians)]
        self.quality_operators = [QualityOperatorAgent(self, i, (0, layout.cells["Q"][i % len(layout.cells["Q"])][1]))
                                  for i in range(humans.n_quality)]
        self.supervisors = [SupervisorAgent(self, i, rest[-1 - i]) for i in range(humans.n_supervisors)]
        self.station_operators = []
        if mode != "robots":
            for i, station in enumerate(self.packing_stations[:humans.n_station_operators]):
                station.operator = StationOperatorAgent(self, i, station.seat)
                self.station_operators.append(station.operator)
        self.pickers = [HumanPickerAgent(self, i, rest[i % len(rest)]) for i in range(humans.n_pickers)]
        self.humans = [*self.pickers, *self.technicians, *self.quality_operators, *self.station_operators,
                       *self.supervisors]

        self.robots: dict[str, RobotAgent] = {}
        if mode != "manual":
            for _ in range(self.config.fleet.n_robots):
                self.add_robot(self.rng.uniform(*self.config.fleet.initial_soc))
        names = ["inventaire", "commandes", "superviseur", "quais", "journal"]
        for name in [*names, *(s.name for s in self.stations), *(t.name for t in self.technicians)]:
            self.bus.register(name)

    def add_robot(self, soc: float = 90.0) -> RobotAgent | None:
        """Ajoute un robot dans une place de garage libre (aussi utilisable en cours de simulation)."""
        taken = {r.pos for r in self.robots.values()}
        free = [c for c in self.layout.cells["K"] if c not in taken]
        if not free:
            return None
        number = max((r.number for r in self.robots.values()), default=0) + 1
        robot = RobotAgent(self, number, free[len(self.robots) * 7 % len(free)], float(soc))
        self.robots[robot.name] = robot
        self.bus.register(robot.name)
        return robot

    def remove_robot(self, name: str) -> bool:
        """Retire un robot à l'arrêt ; ses tâches retournent au tableau."""
        robot = self.robots.get(name)
        if robot is None:
            return False
        robot.drop_everything("retiré de la flotte")
        if robot.charge:
            from robohive.communication.protocols.charging_negotiation import release

            release(robot, robot.charge.station)
        self.traffic.table.release(name)
        self.traffic.plans.pop(name, None)
        del self.robots[name]
        self.inventory.robot_status.pop(name, None)
        self.supervisor.beliefs.pop(name, None)
        self.bus.unregister(name)
        self.grid.remove_agent(robot)
        robot.remove()
        return True

    # --- Services communs aux agents ------------------------------------------------------------------------
    @property
    def tick(self) -> int:
        """Numéro du pas courant."""
        return self.clock.tick

    @property
    def finished(self) -> bool:
        """Vrai quand la journée simulée est terminée."""
        return self.tick >= self.end_tick

    def log(self, kind: str, text: str, **data: Any) -> None:
        """Ajoute une phrase au journal d'événements."""
        self.events.add(self.tick, self.clock.label(), kind, text, **data)

    def send(self, performative: Performative, sender: str, receiver: str, content: dict[str, Any] | None = None,
             ontology: str = "allocation", conversation: str = "") -> None:
        """Construit et envoie un message ACL."""
        message = ACLMessage(performative, sender, receiver, content or {}, ontology, conversation)
        message.reply_with = f"m{message.id}"
        self.bus.send(message)

    def send_reply(self, message: ACLMessage, performative: Performative, **content: Any) -> None:
        """Répond à un message reçu."""
        self.bus.send(message.reply(performative, **content))

    def urgency(self, task: Task) -> float:
        """Urgence d'une tâche, exprimée en « pas gagnés » : priorité commerciale + échéance proche + ancienneté."""
        slack = task.deadline - self.tick
        horizon = self.clock.ticks(120)
        return 12 * task.priority + 60 * max(0.0, 1 - max(0, slack) / horizon) + 0.05 * (self.tick - task.created)

    def route_stops(self, stops: list[Stop], end: Cell) -> list[Stop]:
        """Ordonne des prélèvements pour raccourcir la tournée qui finit en `end`.

        Jusqu'à 4 arrêts, on essaie toutes les permutations (24 au plus) ; au-delà, plus proche voisin.
        """
        def length(route: tuple[Stop, ...]) -> int:
            cells = [s.cell for s in route] + [end]
            return sum(self.layout.distance(a, b) for a, b in zip(cells, cells[1:], strict=False))

        if len(stops) <= 4:
            return list(min(permutations(stops), key=length))
        remaining = sorted(stops, key=lambda s: -self.layout.distance(s.cell, end))
        route = [remaining.pop(0)]
        while remaining:
            closest = min(remaining, key=lambda s: self.layout.distance(route[-1].cell, s.cell))
            remaining.remove(closest)
            route.append(closest)
        return route

    def energy_context(self, robot: RobotAgent) -> EnergyContext:
        """Croyances nécessaires à une décision de recharge (prévision, flotte, file d'attente)."""
        if self._shared_context.get("tick") != self.tick:
            hour = self.clock.hour
            peak, delay = self.forecast.peak(hour, self.config.energy.lookahead_hours)
            self._shared_context = {"tick": self.tick, "hour": hour, "now": self.forecast.ratio(hour), "peak": peak,
                                    "delay": delay, "offpeak": is_offpeak(hour, self.config.energy)}
        shared = self._shared_context
        # Compté à chaque appel : deux robots ne doivent pas partir charger « en même temps » sans se voir.
        operational = [r for r in self.robots.values() if not r.broken]
        online = [s for s in self.inventory.station_status.values() if s["en_service"]]
        nearest = min(online, key=lambda s: self.layout.distance(robot.pos, s["cell"]), default=None)
        queue = 9 if nearest is None else max(0, nearest["occupees"] + nearest["file"] - nearest["places"] + 1)
        if nearest and robot.charge and robot.charge.phase == "charge":
            queue = max(0, queue - 1)  # ne pas se compter soi-même
        return EnergyContext(shared["hour"], shared["now"], shared["peak"], shared["delay"], shared["offpeak"],
                             len(operational), sum(r.charge is not None for r in operational), queue, self.open_count,
                             robot.name)

    def dispatcher_fatigue(self) -> float:
        """Fatigue du dispatcher humain : elle monte de 0 à 1 en huit heures (hypothèse de simulation)."""
        return min(1.0, self.tick / self.clock.ticks(8 * 60))

    # --- Commandes en direct (interface) ---------------------------------------------------------------------
    def set_strategy(self, kind: str, name: str) -> None:
        """Change une stratégie en cours de simulation ; les tâches déjà acceptées se poursuivent."""
        if kind == "allocation":
            self.config.allocation.strategy = name
            self.allocator = make_allocator(name, self)
        elif kind == "planning":
            self.config.planning.strategy = name
            self.traffic.set_strategy(name)
        elif kind == "energy":
            self.config.energy.policy = name
            self.energy_policy = make_energy_policy(self.config.energy)
        else:
            raise ValueError(f"Stratégie inconnue : {kind}")
        self.log("reglage", f"Nouvelle stratégie ({kind}) : {name}")

    def assign_manually(self, task_id: int, robot_name: str) -> str:
        """Ordre donné par une vraie personne (F17). Renvoie la raison d'un refus, ou une chaîne vide."""
        task, robot = self.inventory.tasks.get(task_id), self.robots.get(robot_name)
        if task is None or robot is None or task.state is not TaskState.OPEN:
            return "mission indisponible"
        if reason := robot.refusal_reason(task):
            return reason
        self.send(Performative.REQUEST, self.supervisor.name, robot_name, {"tache": task_id, "type": task.kind.value})
        return ""

    # --- Suivi des tâches ----------------------------------------------------------------------------------
    def on_assigned(self, task: Task, owner: str) -> None:
        """Met à jour les commandes d'une tâche qui vient d'être prise."""
        self.metrics.count("taches_attribuees")
        if task.kind is TaskKind.PICK:
            for order_id in task.orders:
                order = self.inventory.orders[order_id]
                order.robot = owner
                order.set_status(OrderStatus.ASSIGNED, self.tick)
        self.log("tache", f"{owner} obtient : {task.label()}", robot=owner, tache=task.id)

    def release_task(self, task: Task, owner: str, reason: str) -> None:
        """Remet une tâche au tableau et prévient l'initiateur (`CANCEL`)."""
        self.inventory.reopen(task)
        if task.kind is TaskKind.PICK:
            for order_id in task.orders:
                self.inventory.orders[order_id].robot = None
                self.inventory.orders[order_id].set_status(OrderStatus.RECEIVED, self.tick)
        self.metrics.count("reallocations")
        self.send(Performative.CANCEL, owner, self.initiator, {"tache": task.id, "raison": reason})
        self.log("tache", f"{task.label()} rendue par {owner} ({reason}), remise en jeu", tache=task.id)

    # --- Commandes clients -----------------------------------------------------------------------------------
    def create_order(self, lines: dict[int, int], priority: str, carrier: int) -> Order:
        """Enregistre une commande et fixe son échéance : le premier camion raisonnable de son transporteur."""
        lead = self.clock.ticks(self.config.trucks.min_lead_minutes[priority])
        deadline = self.dock_manager.outbound[carrier].next_departure(self.tick + lead)
        order = Order(self._next_order, self.tick, lines, priority, carrier, deadline)
        order.history.append((self.tick, order.status.value))
        self._next_order += 1
        self.inventory.orders[order.id] = order
        self.order_manager.receive_order(order)
        self.metrics.received(order)
        if priority == "express":
            self.log("commande", f"Commande express #{order.id}, départ à {self.clock.label(deadline)}")
        return order

    def _receive_orders(self) -> None:
        """Arrivées aléatoires du pas, transmises aussi au service de prévision."""
        arrivals = self.generator.arrivals(self.clock.hour)
        for _ in range(arrivals):
            self.create_order(*self.generator.draw())
        self.forecast.observe(self.tick, arrivals, self.clock.ticks(60), self.clock.hour)

    # --- Boucle ---------------------------------------------------------------------------------------------
    def step(self) -> None:
        """Un pas de simulation complet."""
        self.bus.advance(self.tick)
        self.scenario.step()
        self._receive_orders()
        self._decide()
        for person in self.humans:
            person.step()
        self.traffic.step()
        for robot in self.robots.values():
            robot.act()
        for station in self.packing_stations:
            station.step()
        self.metrics.sample()
        self.clock.tick += 1

    def _decide(self) -> None:
        """Phase de décision, du moins au plus autonome."""
        for truck in [*self.dock_manager.trucks.values(), *self.dock_manager.outbound]:
            truck.step()
        self.dock_manager.step()
        self.inventory_agent.step()
        self.open_count = len(self.inventory.open_tasks())
        watch_initiator(self)
        holder_alive = not self.central_down if self.initiator == "commandes" else self._elected_alive()
        if holder_alive:
            self.order_manager.step()
            if not self.allocator.centralized:
                self.allocator.step()
        if self.allocator.centralized and not self.central_down:
            self.supervisor.step()
        for station in self.stations:
            station.step()
        for robot in list(self.robots.values()):
            robot.step()

    def _elected_alive(self) -> bool:
        """Le robot élu initiateur est-il toujours en état ?"""
        robot = self.robots.get(self.initiator.split("@")[-1])
        return robot is not None and not robot.broken

    def run(self, hours: float | None = None) -> dict[str, float]:
        """Exécute la simulation (entière ou `hours` heures) et renvoie ses indicateurs."""
        last = self.end_tick
        if hours is not None:
            last = min(last, self.tick + math.ceil(self.clock.ticks(hours * 60)))
        while self.tick < last:
            self.step()
        return self.metrics.summary()
