"""Gestionnaire de quais (F4) : réception, identification des palettes, expédition.

[Cours SMA — agent cognitif] Il possède une représentation de ses quais et des horaires, planifie le
déchargement et regroupe les colis pour que chaque camion parte plein et à l'heure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.orders.orders import OrderStatus, Pallet, Stop, TaskKind
from robohive.orders.trucks import InboundTruck, OutboundTruck

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class DockManagerAgent(mesa.Agent):
    """Attribue les quais et crée les tâches de déchargement, de rangement et de chargement."""

    name = "quais"

    def __init__(self, model: WarehouseEngine) -> None:
        super().__init__(model)
        self.trucks: dict[int, InboundTruck] = {}
        self.docks: list[int | None] = [None] * len(model.layout.cells["R"])
        self.waiting: list[int] = []
        self.outbound: list[OutboundTruck] = []
        self.assigned_parcels: set[int] = set()
        self.receptions: list[dict] = []  # dernières identifications, affichées dans l'interface
        self._schedule()

    def _schedule(self) -> None:
        """Prépare le planning : arrivées avec retard aléatoire, départs réguliers décalés par quai."""
        cfg, clock = self.model.config.trucks, self.model.clock
        for hour in cfg.inbound_hours:
            planned = clock.tick_of_hour(hour)
            delay = self.model.rng_trucks.exponential(cfg.inbound_delay_minutes)
            if planned >= 0:
                self.add_inbound(planned + clock.ticks(delay), planned)
        carriers = len(self.model.layout.cells["X"])
        period = clock.ticks(cfg.outbound_every_hours * 60)
        for carrier in range(carriers):
            first = clock.ticks(60) + carrier * period // carriers
            self.outbound.append(OutboundTruck(self.model, carrier, first, period))

    def add_inbound(self, arrival: int, planned: int | None = None) -> InboundTruck:
        """Ajoute un camion entrant (planning ou événement déclenché en direct)."""
        number = len(self.trucks) + 1
        truck = InboundTruck(self.model, number, arrival, planned if planned is not None else arrival)
        self.model.bus.register(truck.name)
        self.trucks[number] = truck
        return truck

    def step(self) -> None:
        """Lit les messages des camions, attribue les quais, prépare les chargements."""
        for message in self.model.bus.receive(self.name):
            truck = self.trucks[message.content["camion"]]
            if message.content["evenement"] == "arrive":
                late = message.content["retard_min"]
                # Le message peut arriver après la perception directe : ne jamais mettre un camion à quai deux fois.
                if truck.state == "attente" and truck.number not in self.waiting:
                    self.waiting.append(truck.number)
                delay = f" avec {late} min de retard" if late > 2 else ""
                self.model.log("camion", f"Camion {truck.name} arrivé{delay}")
        # Perception directe du quai : un camion reparti libère la place même si son message s'est perdu.
        for i, number in enumerate(self.docks):
            if number is not None and self.trucks[number].state == "parti":
                self.docks[i] = None
                self.model.log("camion", f"Camion {self.trucks[number].name} vide, il repart")
        for truck in self.trucks.values():
            if truck.state == "attente" and truck.number not in self.waiting and truck.dock is None:
                self.waiting.append(truck.number)
        while self.waiting and None in self.docks:
            self._dock(self.trucks[self.waiting.pop(0)], self.docks.index(None))
        if self.model.tick % 3 == 0:
            self._plan_loading()

    def _dock(self, truck: InboundTruck, dock: int) -> None:
        """Met un camion à quai, découvre son contenu et crée les tâches de déchargement."""
        model, cfg = self.model, self.model.config
        self.docks[dock] = truck.number
        truck.dock, truck.state = dock, "a_quai"
        cell = model.layout.cells["R"][dock]
        buffers = sorted(model.layout.cells["r"], key=lambda c: model.layout.distance(cell, c))
        deadline = model.tick + model.clock.ticks(75)
        for i, sku in enumerate(model.inventory.lowest_stock(cfg.trucks.inbound_pallets)):
            pallet = model.inventory.new_pallet(sku, cfg.trucks.pallet_units)
            truck.pallets.append(pallet.id)
            stops = [Stop(cell, "unload", cfg.work.unload, ref=truck.number),
                     Stop(buffers[i % min(3, len(buffers))], "deposit", cfg.work.drop)]
            model.inventory.post_task(TaskKind.UNLOAD, stops, model.tick, deadline, priority=1.3,
                                      pallet=pallet.id, truck=truck.number)
        truck.total = len(truck.pallets)
        model.log("camion", f"Camion {truck.name} au quai de réception {dock + 1} : {truck.total} palettes")

    def identify(self, pallet: Pallet) -> None:
        """Identifie une palette déposée, puis décide : rangement direct ou contrôle qualité humain."""
        model = self.model
        result = model.vision.identify(pallet)
        self.receptions = [*self.receptions[-11:], result | {"tick": model.tick, "palette": pallet.id}]
        if result["confidence"] < model.config.vision.threshold and model.quality_operators:
            cells = model.layout.cells["Q"]
            stops = [Stop(pallet.cell, "take", model.config.work.lift),
                     Stop(cells[pallet.id % len(cells)], "inspect", model.config.work.drop)]
            model.inventory.post_task(TaskKind.PUTAWAY, stops, model.tick,
                                      model.tick + model.clock.ticks(45), priority=1.1, pallet=pallet.id)
            model.metrics.count("controles_qualite")
            model.log("qualite", f"Palette {pallet.id} : « {result['label']} » à {result['confidence']:.0%} "
                                 "de confiance, envoyée au contrôle qualité")
        else:
            self.post_putaway(pallet)

    def post_putaway(self, pallet: Pallet) -> None:
        """Crée la tâche de rangement. Un stock presque vide devient un réapprovisionnement urgent."""
        model = self.model
        shelf = model.inventory.by_sku[pallet.target_sku if pallet.target_sku is not None else pallet.sku]
        urgent = shelf.available < 0.15 * shelf.capacity
        stops = [Stop(pallet.cell, "take", model.config.work.lift),
                 Stop(shelf.spot.access, "store", model.config.work.store, sku=shelf.sku)]
        model.inventory.post_task(TaskKind.REPLENISH if urgent else TaskKind.PUTAWAY, stops, model.tick,
                                  model.tick + model.clock.ticks(30 if urgent else 90),
                                  priority=1.5 if urgent else 0.9, pallet=pallet.id)

    # --- Expédition --------------------------------------------------------------------------------
    def _plan_loading(self) -> None:
        """Regroupe les colis prêts par transporteur : lot complet, colis ancien ou départ imminent."""
        model = self.model
        capacity = model.config.fleet.capacity_parcels
        ready: dict[int, list[int]] = {}
        for station in model.packing_stations:
            for order_id in station.output:
                if order_id not in self.assigned_parcels:
                    ready.setdefault(model.inventory.orders[order_id].carrier, []).append(order_id)
        for carrier, parcels in ready.items():
            departure = self.outbound[carrier].departure
            oldest = min(model.inventory.orders[p].history[-1][0] for p in parcels)
            pressing = departure - model.tick < model.clock.ticks(40)
            waiting_long = model.tick - oldest > model.clock.ticks(15)
            for i in range(0, len(parcels), capacity):
                batch = parcels[i:i + capacity]
                if len(batch) == capacity or pressing or waiting_long:
                    self._post_load(carrier, batch, departure)

    def _post_load(self, carrier: int, batch: list[int], departure: int) -> None:
        """Crée la tâche de chargement d'un lot de colis."""
        model = self.model
        stations = sorted({model.inventory.orders[o].station for o in batch})
        stops = [Stop(model.packing_stations[s].exit, "collect", model.config.work.lift, ref=s) for s in stations]
        stops.append(Stop(model.layout.cells["X"][carrier], "load", model.config.work.drop, ref=carrier))
        model.inventory.post_task(TaskKind.LOAD, stops, model.tick, departure, priority=1.8, orders=list(batch))
        self.assigned_parcels.update(batch)

    def load(self, carrier: int, parcels: list[int]) -> None:
        """Enregistre des colis chargés (ou posés au quai si le camion suivant n'est pas encore là)."""
        for order_id in parcels:
            order = self.model.inventory.orders[order_id]
            order.set_status(OrderStatus.LOADED, self.model.tick)
            self.model.metrics.loaded(order, self.model.tick)
        self.outbound[carrier].parcels.extend(parcels)

    def ship(self, truck: OutboundTruck) -> None:
        """Départ d'un camion : ses commandes sont expédiées, en retard si ce n'était pas leur camion."""
        model = self.model
        for order_id in truck.parcels:
            order = model.inventory.orders[order_id]
            order.set_status(OrderStatus.SHIPPED, model.tick)
            order.shipped_at = model.tick
            order.late = model.tick > order.deadline
            model.metrics.shipped(order)
        model.log("camion", f"Départ du camion {truck.name} avec {len(truck.parcels)} colis")
        truck.parcels = []
