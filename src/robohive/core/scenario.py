"""Événements d'un scénario et actions déclenchées en direct (F13, panneau de contrôle §10.3).

Un même jeu d'actions sert aux scénarios YAML et aux boutons de l'interface : ce que l'on montre en direct
est exactement ce qui est mesuré dans les campagnes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.core.config import ScenarioEvent
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class ScenarioPlayer:
    """Déclenche les événements à l'heure prévue."""

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine
        self.agenda: list[tuple[int, str, str | None, float | None]] = []
        opposite = {"station_down": "station_up", "aisle_blocked": "aisle_cleared", "central_down": "central_up",
                    "network_loss": "network_loss"}
        for event in engine.config.events:
            tick = engine.clock.tick_of_hour(event.hour)
            self.agenda.append((tick, event.type, event.target, event.value))
            if event.duration_hours and event.type in opposite:
                end = engine.clock.tick_of_hour(event.hour + event.duration_hours)
                self.agenda.append((end, opposite[event.type], event.target, 0.0))

    def step(self) -> None:
        """Déclenche les événements échus, puis tire les pannes aléatoires éventuelles."""
        due = [e for e in self.agenda if e[0] <= self.engine.tick]
        self.agenda = [e for e in self.agenda if e[0] > self.engine.tick]
        for _, kind, target, value in due:
            self.trigger(ScenarioEvent(hour=0, type=kind, target=target, value=value))
        mtbf = self.engine.config.failures.robot_mtbf_hours
        if mtbf > 0:
            probability = self.engine.config.tick_seconds / 3600 / mtbf
            for robot in self.engine.robots.values():
                if not robot.broken and self.engine.rng.random() < probability:
                    robot.break_down("panne mécanique")

    def trigger(self, event: ScenarioEvent) -> bool:
        """Exécute une action. Renvoie faux si sa cible n'existe pas."""
        return getattr(self, f"_{event.type}")(event.target, event.value)

    def _robot_breakdown(self, target: str | None, _: float | None) -> bool:
        """Met un robot en panne ; sans cible, choisit un robot chargé au milieu d'une allée."""
        engine = self.engine
        candidates = [r for r in engine.robots.values() if not r.broken]
        if target:
            candidates = [r for r in candidates if r.name == target]
        elif in_aisle := [r for r in candidates if engine.layout.is_floor(r.pos)]:
            candidates = [r for r in in_aisle if r.cargo.loaded] or in_aisle
        if not candidates:
            return False
        candidates[0].break_down("panne mécanique")
        return True

    def _station(self, target: str | None, online: bool) -> bool:
        """Change l'état d'une station (la première si aucune n'est précisée)."""
        stations = [s for s in self.engine.stations if target in (None, s.name)]
        if not stations:
            return False
        stations[0].set_online(online)
        self.engine.log("station", f"{stations[0].name} {'remise en service' if online else 'hors service'}")
        return True

    def _station_down(self, target: str | None, _: float | None) -> bool:
        return self._station(target, False)

    def _station_up(self, target: str | None, _: float | None) -> bool:
        return self._station(target, True)

    def _cell(self, target: str | None) -> Cell | None:
        """Case désignée par un nom d'étagère (« F-03 ») ou par « x,y » ; par défaut une allée centrale."""
        layout = self.engine.layout
        if target is None:
            return layout.shelves[len(layout.shelves) // 2].access
        for shelf in layout.shelves:
            if shelf.id == target:
                return shelf.access
        parts = target.split(",")
        if len(parts) == 2 and all(p.strip().isdigit() for p in parts):
            cell = (int(parts[0]), int(parts[1]))
            return cell if layout.is_floor(cell) else None
        return None

    def _aisle_blocked(self, target: str | None, _: float | None) -> bool:
        cell = self._cell(target)
        if cell is None or any(r.pos == cell for r in self.engine.robots.values()):
            return False
        self.engine.traffic.spills.add(cell)
        self.engine.log("allee", f"Produit renversé, {self.engine.layout.location_name(cell)} bloquée", cell=cell)
        return True

    def _aisle_cleared(self, target: str | None, _: float | None) -> bool:
        cell = self._cell(target)
        self.engine.traffic.spills.discard(cell)
        return cell is not None

    def _central_down(self, _: str | None, __: float | None) -> bool:
        self.engine.central_down = True
        self.engine.log("serveur", "Le serveur central est tombé en panne")
        return True

    def _central_up(self, _: str | None, __: float | None) -> bool:
        self.engine.central_down = False
        self.engine.log("serveur", "Le serveur central est rétabli")
        return True

    def _network_loss(self, _: str | None, value: float | None) -> bool:
        self.engine.config.network.loss = min(0.9, max(0.0, value or 0.0))
        self.engine.log("reseau", f"Perte de messages réglée à {self.engine.config.network.loss:.0%}")
        return True

    def _truck_arrival(self, _: str | None, value: float | None) -> bool:
        for _ in range(int(value or 1)):
            self.engine.dock_manager.add_inbound(self.engine.tick + 1)
        return True

    def _order_burst(self, _: str | None, value: float | None) -> bool:
        count = int(min(200, value or 20))
        for _ in range(count):
            self.engine.create_order(*self.engine.generator.draw())
        self.engine.forecast.observe(self.engine.tick, count, self.engine.clock.ticks(60), self.engine.clock.hour)
        self.engine.log("commande", f"Pic soudain : {count} commandes reçues d'un coup")
        return True
