"""Effets physiques des gestes : décharger, ranger, prélever, emballer, charger.

Ce module est le seul à modifier le stock et l'état des commandes à la suite d'un geste. Les agents
décident ; `Operations` applique, et sait **annuler** (robot en panne) sans perdre un seul article.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.agents.carrier import Cargo, Carrier
from robohive.orders.orders import OrderStatus, Stop, Task, TaskKind, TaskState

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class Operations:
    """Applique, chronomètre et annule les étapes des tâches."""

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine

    def duration(self, carrier: Carrier, stop: Stop) -> int:
        """Durée du geste en pas.

        Au rayonnage, un robot en mode hybride ne fait que soulever le bac (l'humain prélèvera au poste),
        alors qu'en mode robotisé il doit saisir chaque article, ce qui est plus long et échoue parfois.
        """
        work, engine = self.engine.config.work, self.engine
        if stop.action != "pick":
            return stop.duration
        if getattr(carrier, "is_human", False):
            base = work.human_pick
        elif engine.config.mode == "robots":
            base = work.robot_pick
            if engine.rng.random() < work.robot_pick_failure:
                base += work.robot_pick  # saisie ratée : le robot recommence
                engine.metrics.count("saisies_ratees")
        else:
            base = work.lift
        if engine.inventory.by_sku[stop.sku].misplaced:
            base += work.misplaced_search  # l'article n'est pas celui attendu : il faut chercher
        return base

    def apply(self, carrier: Carrier, stop: Stop) -> None:
        """Applique l'effet d'une étape terminée."""
        getattr(self, f"_do_{stop.action}")(carrier, stop)

    # --- Réception ---------------------------------------------------------------------------------
    def _do_unload(self, carrier: Carrier, stop: Stop) -> None:
        """Sort une palette du camion."""
        truck = self.engine.dock_manager.trucks[stop.ref]
        pallet = self.engine.inventory.pallets[carrier.task.pallet]
        truck.pallets.remove(pallet.id)
        carrier.cargo.pallet = pallet

    def _do_deposit(self, carrier: Carrier, stop: Stop) -> None:
        """Pose la palette en zone de réception, où elle est identifiée."""
        pallet, carrier.cargo.pallet = carrier.cargo.pallet, None
        pallet.cell = stop.cell
        self.engine.dock_manager.identify(pallet)

    def _do_take(self, carrier: Carrier, stop: Stop) -> None:
        """Prend une palette posée au sol (réception ou contrôle qualité)."""
        carrier.cargo.pallet = self.engine.inventory.pallets[carrier.task.pallet]
        carrier.cargo.pallet.cell = None

    def _do_store(self, carrier: Carrier, stop: Stop) -> None:
        """Range la palette dans l'étagère."""
        pallet, carrier.cargo.pallet = carrier.cargo.pallet, None
        if pallet.target_sku is not None and pallet.target_sku != pallet.sku:
            self.engine.metrics.count("palettes_mal_rangees")
        self.engine.inventory.store(pallet)

    def _do_inspect(self, carrier: Carrier, stop: Stop) -> None:
        """Confie une palette douteuse à l'opérateur qualité."""
        pallet, carrier.cargo.pallet = carrier.cargo.pallet, None
        pallet.cell = stop.cell
        self.engine.quality_queue.append(pallet.id)

    # --- Commandes ---------------------------------------------------------------------------------
    def _do_pick(self, carrier: Carrier, stop: Stop) -> None:
        """Prélève une ligne de commande."""
        if self.engine.inventory.withdraw(stop.ref, stop.sku, stop.units):
            self.engine.log("qualite", f"{carrier.name} a trouvé des articles mal rangés en "
                                       f"{self.engine.inventory.by_sku[stop.sku].spot.id}, stock corrigé")
        carrier.cargo.items.setdefault(stop.ref, {})[stop.sku] = stop.units
        order = self.engine.inventory.orders[stop.ref]
        if carrier.cargo.items[stop.ref] == order.lines:
            order.set_status(OrderStatus.PICKED, self.engine.tick)

    def _do_pack(self, carrier: Carrier, stop: Stop) -> None:
        """Remet les commandes prélevées au poste d'emballage."""
        station = self.engine.packing_stations[stop.ref]
        for order_id in carrier.cargo.items:
            station.receive(order_id, picked_by=carrier)
        carrier.cargo = Cargo()

    # --- Expédition --------------------------------------------------------------------------------
    def _do_collect(self, carrier: Carrier, stop: Stop) -> None:
        """Prend les colis prêts d'un poste d'emballage."""
        output = self.engine.packing_stations[stop.ref].output
        for order_id in [o for o in carrier.task.orders if o in output]:
            output.remove(order_id)
            carrier.cargo.parcels.append(order_id)

    def _do_load(self, carrier: Carrier, stop: Stop) -> None:
        """Charge les colis dans le camion du transporteur."""
        parcels, carrier.cargo.parcels = carrier.cargo.parcels, []
        self.engine.dock_manager.load(stop.ref, parcels)

    # --- Fin et annulation ---------------------------------------------------------------------------
    def complete(self, carrier: Carrier, task: Task) -> None:
        """Clôt une tâche terminée : elle quitte le tableau et son exécutant informe l'initiateur."""
        self.engine.inventory.finish(task)
        self.engine.metrics.task_done(task, self.engine.tick)
        carrier_report = getattr(carrier, "report_done", None)
        if carrier_report:
            carrier_report(task)

    def rollback(self, carrier: Carrier, task: Task) -> None:
        """Défait les effets partiels d'une tâche interrompue (conservation du stock).

        Hypothèse de simulation : le technicien remet la marchandise à son point de départ.
        """
        cargo, inventory = carrier.cargo, self.engine.inventory
        for order_id, lines in cargo.items.items():
            for sku, units in lines.items():
                inventory.give_back(order_id, sku, units)
            inventory.orders[order_id].set_status(OrderStatus.RECEIVED, self.engine.tick)
        if cargo.pallet:
            if task.kind is TaskKind.UNLOAD:
                self.engine.dock_manager.trucks[task.truck].pallets.append(cargo.pallet.id)
            else:
                cargo.pallet.cell = task.stops[0].cell
        for order_id in cargo.parcels:
            order = inventory.orders[order_id]
            self.engine.packing_stations[order.station].output.append(order_id)
        carrier.cargo = Cargo()
        task.state = TaskState.ASSIGNED  # `release_task` la rouvrira explicitement
