"""Combien de robots et de places de recharge ? (F16, Ray Tune)

[Cours Architectures — Ray Tune] Tune lance de nombreux essais en parallèle, chacun avec sa configuration, et
rassemble les résultats. Ici un essai = (nombre de robots, nombre de places de recharge) simulé sur plusieurs journées.

Objectif : le **coût par commande partie à temps**. Trop peu de robots : des commandes en retard. Trop de robots : on
paie des machines qui se gênent dans les allées. Comme il n'y a que 21 combinaisons, on les essaie toutes (grille) : le
résultat est certain, là où une recherche aléatoire pourrait passer à côté.

Usage : python -m robohive.experiments.fleet_sizing_tune [--seeds 3] [--workers 8]
Sortie : experiments/results/dimensionnement.csv
"""

from __future__ import annotations

import argparse
import sys
import time

import pandas as pd

from robohive.core.config import ROOT
from robohive.experiments.runner_ray import DEFAULT_WORKERS, Job, run_job

ROBOTS = [4, 6, 8, 10, 12, 14, 16]
CHARGERS = [2, 3, 4]  # le plan « moyen » offre quatre places
OUTPUT = ROOT / "experiments" / "results" / "dimensionnement.csv"


def trial(config: dict) -> dict[str, float]:
    """Un essai : moyenne de plusieurs journées avec la même flotte."""
    fleet = {"fleet": {"n_robots": config["robots"], "n_chargers": config["places"]}}
    days = pd.DataFrame([run_job(Job("dimensionnement", "essai", "journee_type", seed, fleet))
                         for seed in range(1, config["journees"] + 1)])
    on_time = days["taux_a_temps"].mean()
    cost = days["cout_par_commande"].mean()
    return {"taux_a_temps": on_time, "delai_moyen_min": days["delai_moyen_min"].mean(), "cout_par_commande": cost,
            "cout_par_commande_a_temps": cost / max(on_time, 0.01), "utilisation": days["utilisation"].mean()}


def main() -> None:
    """Lance la grille d'essais et enregistre le tableau."""
    import ray
    from ray import tune

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    args = parser.parse_args()
    start = time.perf_counter()
    ray.init(num_cpus=args.workers, include_dashboard=False, log_to_driver=False, logging_level="ERROR")
    space = {"robots": tune.grid_search(ROBOTS), "places": tune.grid_search(CHARGERS), "journees": args.seeds}
    results = tune.Tuner(trial, param_space=space, run_config=tune.RunConfig(verbose=0)).fit()
    if results.errors:
        raise results.errors[0]
    kept = ["taux_a_temps", "delai_moyen_min", "cout_par_commande", "cout_par_commande_a_temps", "utilisation"]
    table = pd.DataFrame([{"robots": r.config["robots"], "places": r.config["places"],
                           **{k: round(r.metrics[k], 4) for k in kept}} for r in results])
    table = table.sort_values(["robots", "places"])
    table.to_csv(OUTPUT, index=False)
    ray.shutdown()
    print(table.pivot(index="robots", columns="places", values="cout_par_commande_a_temps").to_string())
    print("Meilleur essai :", table.loc[table["cout_par_commande_a_temps"].idxmin()].to_dict())
    print(f"{len(table) * args.seeds} simulations en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
