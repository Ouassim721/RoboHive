"""Modèle économique et social simplifié (F19, §11).

Provisoire au Sprint 1 : coût par commande. Le modèle d'emplois complet arrive au Sprint 9.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robohive.core.config import CONFIGS, read_yaml

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


def load_assumptions() -> dict:
    """Hypothèses économiques, toutes regroupées dans configs/economics.yaml avec leur statut."""
    return read_yaml(CONFIGS / "economics.yaml")


def cost_per_order(engine: WarehouseEngine, hours: float, orders: int) -> float:
    """Coût direct par commande : salaires chargés + amortissement des robots + électricité."""
    values = load_assumptions()["couts"]
    staff = {"preparateur": len(engine.pickers), "operateur": len(engine.station_operators),
             "technicien": len(engine.technicians), "qualite": len(engine.quality_operators),
             "superviseur": len(engine.supervisors)}
    wages = sum(count * values["salaire_horaire_charge"][role] for role, count in staff.items())
    machines = len(engine.robots) * values["robot_horaire"]
    if engine.config.mode == "robots":
        machines += len(engine.packing_stations) * values["emballeuse_horaire"]
    return ((wages + machines) * hours + engine.metrics.energy_cost) / max(1, orders)
