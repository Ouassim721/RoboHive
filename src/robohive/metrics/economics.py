"""Modèle économique et social simplifié (F19, §11).

Deux questions :
- **combien coûte une commande ?** salaires, amortissement des robots, électricité (`cost_per_order`) ;
- **que deviennent les emplois ?** (`jobs_by_mode`) À partir des productivités **mesurées** dans la simulation, on
  calcule les postes nécessaires pour un même volume, puis pour un volume plus grand permis par la capacité gagnée.

Ce n'est pas une prévision économique : toutes les autres valeurs sont des hypothèses explicites
(`configs/economics.yaml`), et `sensitivity` vérifie si la conclusion tient quand elles varient de ±50 %.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

import pandas as pd

from robohive.core.config import CONFIGS, ROOT, read_yaml

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine

ROLES = {"preparateur": "Préparateurs à pied", "operateur": "Opérateurs aux stations", "technicien": "Techniciens",
         "superviseur": "Superviseurs de flotte", "qualite": "Contrôle qualité", "quais": "Quais et transport",
         "planification": "Planification et données", "encadrement": "Encadrement"}
MODES = {"M1 manuel": "manual", "M2 robotisé": "robots", "M3 hybride": "hybrid"}
CAPACITY_FILE = ROOT / "experiments" / "results" / "capacite_resume.csv"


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


def measured_capacity() -> dict[str, float]:
    """Commandes par heure au maximum de chaque mode, mesurées par la campagne `capacite`."""
    table = pd.read_csv(CAPACITY_FILE).set_index("variante")["commandes_par_heure_moy"]
    return {name: float(table[name]) for name in MODES}


def jobs_by_mode(capacity: dict[str, float], assumptions: dict[str, Any] | None = None, pickers: int = 12,
                 operators: int = 4, robots: int = 12) -> dict[str, dict[str, float]]:
    """Postes par métier, dans un entrepôt de référence, pour chaque mode.

    `pickers`, `operators`, `robots` : effectifs de l'entrepôt simulé qui a donné `capacity`.

        V0 (volume de référence) est le volume que traitent les `reference_emplois` postes du mode manuel.
        postes d'un métier = volume / productivité du métier

    Les modes robotisés apparaissent deux fois : à volume égal, puis en remplissant la capacité gagnée
    (capacité du mode / capacité du manuel, toutes deux mesurées).
    """
    a = assumptions or load_assumptions()["emplois"]
    manual = capacity["M1 manuel"]
    per_order = (pickers + operators) / manual + (a["quais_pour_100_commandes_h"]
                                                  + a["qualite_pour_100_commandes_h"]) / 100
    fixed = a["reference_emplois"] * a["part_fixe_reference"]
    volume = (a["reference_emplois"] - fixed) / per_order

    def staff(mode: str, demand: float) -> dict[str, float]:
        """Postes nécessaires pour traiter `demand` commandes par heure."""
        rate = capacity[mode]
        fleet = robots * demand / rate if mode != "M1 manuel" else 0.0
        return {"preparateur": pickers * demand / rate if mode == "M1 manuel" else 0.0,
                "operateur": operators * demand / rate if mode != "M2 robotisé" else 0.0,
                "technicien": fleet / a["robots_par_technicien"],
                "superviseur": fleet / a["robots_par_superviseur"],
                "qualite": a["qualite_pour_100_commandes_h"] * demand / 100,
                "quais": a["quais_pour_100_commandes_h"] * demand / 100,
                "planification": a["planification_et_donnees"] if fleet else 0.0, "encadrement": fixed}

    return {"M1 manuel": staff("M1 manuel", volume), "M2 robotisé": staff("M2 robotisé", volume),
            "M3 hybride": staff("M3 hybride", volume),
            "M2, volume accru": staff("M2 robotisé", volume * extra_volume("M2 robotisé", capacity, a)),
            "M3, volume accru": staff("M3 hybride", volume * extra_volume("M3 hybride", capacity, a))}


def extra_volume(mode: str, capacity: dict[str, float], a: dict[str, Any]) -> float:
    """Multiplicateur de volume permis par la capacité gagnée (1 = pas de croissance)."""
    return 1 + max(0.0, capacity[mode] / capacity["M1 manuel"] - 1) * a["part_capacite_utilisee"]


def break_even_volume(jobs: dict[str, dict[str, float]], mode: str = "M3 hybride") -> float:
    """Multiplicateur de volume qu'il faudrait pour retrouver autant de postes qu'en manuel.

    Les postes fixes (encadrement, planification) ne dépendent pas du volume, les autres lui sont proportionnels.
    """
    fixed = jobs[mode]["encadrement"] + jobs[mode]["planification"]
    return (sum(jobs["M1 manuel"].values()) - fixed) / (sum(jobs[mode].values()) - fixed)


def hardship(staff: dict[str, float], assumptions: dict[str, Any] | None = None) -> float:
    """Pénibilité moyenne d'un poste, de 0 à 10."""
    index = (assumptions or load_assumptions()["emplois"])["penibilite"]
    return sum(index[role] * n for role, n in staff.items()) / max(1e-9, sum(staff.values()))


def sensitivity(capacity: dict[str, float], change: float = 0.5) -> list[dict[str, Any]]:
    """Fait varier chaque hypothèse de ±`change` et recalcule le solde d'emplois du mode hybride."""
    base = load_assumptions()["emplois"]
    rows = []
    for key, value in base.items():
        if key in ("penibilite", "reference_emplois"):
            continue
        totals = []
        for factor in (1 - change, 1 + change):
            varied = copy.deepcopy(base)
            varied[key] = value * factor
            jobs = jobs_by_mode(capacity, varied)
            totals.append(sum(jobs["M3, volume accru"].values()) - base["reference_emplois"])
        rows.append({"hypothese": key, "moins": round(totals[0], 1), "plus": round(totals[1], 1)})
    return rows


def jobs_report() -> dict[str, Any] | None:
    """Tout ce qu'affiche le panneau « Emplois », ou rien si la capacité n'a pas encore été mesurée."""
    if not CAPACITY_FILE.exists():
        return None
    capacity = measured_capacity()
    jobs = jobs_by_mode(capacity)
    return {"roles": ROLES, "capacite": {k: round(v, 1) for k, v in capacity.items()},
            "modes": [{"nom": name, "postes": {r: round(n, 1) for r, n in staff.items()},
                       "total": round(sum(staff.values()), 1), "penibilite": round(hardship(staff), 1)}
                      for name, staff in jobs.items()],
            "volume_supplementaire": round(extra_volume("M3 hybride", capacity, load_assumptions()["emplois"]) - 1, 3),
            "volume_equilibre": round(break_even_volume(jobs), 1),
            "sensibilite": sensitivity(capacity)}
