"""Indicateurs de performance (KPI, §9.1).

Toutes les mesures viennent d'ici, que la simulation tourne dans l'interface ou dans une campagne Ray.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Any

import numpy as np

from robohive.metrics.economics import cost_per_order

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine
    from robohive.orders.orders import Order, Task


class Metrics:
    """Compteurs, séries temporelles et synthèse d'une simulation."""

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine
        self.counters: Counter[str] = Counter()
        self.orders_received = 0
        self.lead_ticks: list[int] = []
        self.packed_ticks: list[int] = []
        self.late = 0
        self.on_time = 0
        self.energy_kwh = 0.0
        self.energy_cost = 0.0
        self.task_ticks: list[int] = []
        self.series: list[dict[str, float]] = []
        self._available_sum = 0.0
        self._available_min = 1.0
        self._last_stop: dict[str, int] = {}
        self._packed_window = 0

    # --- Enregistrement des faits ---------------------------------------------------------------------------
    def count(self, name: str, amount: int = 1) -> None:
        """Incrémente un compteur."""
        self.counters[name] += amount

    def received(self, order: Order) -> None:
        """Nouvelle commande."""
        self.orders_received += 1

    def packed(self, tick: int) -> None:
        """Colis emballé (sert au débit horaire)."""
        self.packed_ticks.append(tick)
        self._packed_window += 1

    def loaded(self, order: Order, tick: int) -> None:
        """Colis chargé : le délai de traitement s'arrête ici."""
        self.lead_ticks.append(tick - order.created)

    def shipped(self, order: Order) -> None:
        """Commande partie, à temps ou en retard."""
        if order.late:
            self.late += 1
        else:
            self.on_time += 1

    def task_done(self, task: Task, tick: int) -> None:
        """Durée d'exécution d'une tâche terminée."""
        self.task_ticks.append(tick - (task.started or tick))

    def energy(self, kwh: float, cost: float) -> None:
        """Énergie reçue par une batterie, et son prix au tarif du moment."""
        self.energy_kwh += kwh
        self.energy_cost += cost

    def safety_stop(self, robot: str, tick: int) -> None:
        """Arrêt devant un humain ; des pas consécutifs comptent pour un seul arrêt."""
        if tick - self._last_stop.get(robot, -10) > 1:
            self.count("arrets_securite")
        self._last_stop[robot] = tick

    def sample(self) -> None:
        """Échantillonne l'état de la flotte (moyenne à chaque pas, courbe toutes les 5 minutes)."""
        engine = self.engine
        robots = engine.robots.values()
        total = max(1, len(robots))
        available = sum(r.available for r in robots)
        self._available_sum += available / total
        self._available_min = min(self._available_min, available / total)
        if engine.tick % 30 == 0:
            self.series.append({
                "tick": engine.tick, "hour": round(engine.clock.hour, 3), "available": available,
                "working": sum(r.task is not None for r in robots),
                "charging": sum(r.charge is not None for r in robots), "broken": sum(r.broken for r in robots),
                "soc": round(float(np.mean([r.battery.soc for r in robots])) if robots else 0.0, 1),
                "open_tasks": engine.open_count, "packed": self._packed_window,
                "demand": round(engine.forecast.ratio(engine.clock.hour) * engine.forecast.mean * 2, 2),
                "messages": sum(engine.bus.sent.values())})
            self._packed_window = 0

    # --- Synthèse ---------------------------------------------------------------------------------------------
    def on_time_rate(self) -> float:
        """Part des commandes dont l'échéance est passée et qui sont parties à temps."""
        now = self.engine.tick
        due = [o for o in self.engine.inventory.orders.values() if o.deadline < now]
        if not due:
            return 1.0
        return sum(o.shipped_at is not None and not o.late for o in due) / len(due)

    def live(self) -> dict[str, Any]:
        """Indicateurs affichés en direct."""
        engine = self.engine
        hour = engine.clock.ticks(60)
        recent = sum(t > engine.tick - hour for t in self.packed_ticks[-400:])
        overdue = sum(o.deadline < engine.tick and (o.late or o.shipped_at is None)
                      for o in engine.inventory.orders.values())
        lead = self.lead_ticks[-200:]
        robots = engine.robots.values()
        distance = sum(r.distance_empty + r.distance_loaded for r in robots)
        walked = sum(h.body.cells_walked for h in engine.humans)
        meters = engine.config.cell_meters
        return {
            "recues": self.orders_received, "emballees": len(self.packed_ticks), "expediees": self.on_time + self.late,
            "debit_heure": round(recent * hour / max(1, min(hour, engine.tick))), "retards": overdue,
            "a_temps": round(self.on_time_rate(), 4),
            "delai_min": round(float(np.mean(lead)) * engine.config.tick_seconds / 60, 1) if lead else 0.0,
            "distance_km": round(distance * meters / 1000, 1), "marche_km": round(walked * meters / 1000, 1),
            "energie_kwh": round(self.energy_kwh, 1), "cout_energie": round(self.energy_cost, 2),
            "messages": sum(engine.bus.sent.values()), "messages_perdus": engine.bus.lost,
            "par_performative": dict(engine.bus.sent),
            **{name: self.counters[name] for name in (
                "collisions", "quasi_collisions", "interblocages", "arrets_securite", "negociations", "reallocations",
                "robots_a_plat", "pannes_robot", "controles_qualite", "palettes_mal_rangees", "erreurs_preparation",
                "commandes_regroupees")}}

    def summary(self) -> dict[str, float]:
        """Ligne de résultats d'une simulation, utilisée par les campagnes."""
        engine, cfg = self.engine, self.engine.config
        hours = max(1e-9, engine.tick * cfg.tick_seconds / 3600)
        to_minutes = cfg.tick_seconds / 60
        robots = list(engine.robots.values())
        n, ticks, km = max(1, len(robots)), max(1, engine.tick), cfg.cell_meters / 1000
        lead = np.array(self.lead_ticks or [0]) * to_minutes
        empty = sum(r.distance_empty for r in robots) * km
        loaded = sum(r.distance_loaded for r in robots) * km
        packed = len(self.packed_ticks)
        pickers = engine.pickers
        result = {
            "commandes_recues": self.orders_received, "commandes_emballees": packed,
            "commandes_par_heure": packed / hours, "delai_moyen_min": float(lead.mean()),
            "delai_p95_min": float(np.percentile(lead, 95)), "taux_a_temps": self.on_time_rate(),
            "retards": self.late, "utilisation": sum(r.busy_ticks for r in robots) / (n * ticks),
            "disponibilite_moy": self._available_sum / ticks, "disponibilite_min": self._available_min,
            "distance_vide_km": empty, "distance_charge_km": loaded, "distance_km": empty + loaded,
            "distance_par_commande_m": 1000 * (empty + loaded) / max(1, packed),
            "attente_borne_min": sum(r.wait_charger_ticks for r in robots) * to_minutes / n,
            "energie_kwh": self.energy_kwh, "cout_energie": self.energy_cost,
            "marche_humaine_km": sum(h.body.cells_walked for h in engine.humans) * km,
            "marche_par_preparateur_km": sum(p.body.cells_walked for p in pickers) * km / max(1, len(pickers)),
            "fatigue_max": max((h.body.fatigue for h in engine.humans), default=0.0),
            "messages": sum(engine.bus.sent.values()), "messages_perdus": engine.bus.lost,
            "messages_par_commande": sum(engine.bus.sent.values()) / max(1, packed),
            "ecart_stock": engine.inventory.check_integrity(),
        }
        for name in ("collisions", "quasi_collisions", "interblocages", "arrets_securite", "negociations",
                     "reallocations", "robots_a_plat", "pannes_robot", "erreurs_preparation", "palettes_mal_rangees",
                     "controles_qualite", "ruptures", "commandes_regroupees", "elections"):
            result[name] = self.counters[name]
        result["cout_par_commande"] = cost_per_order(engine, hours, packed)
        return {k: round(v, 4) if isinstance(v, float) else v for k, v in result.items()}
