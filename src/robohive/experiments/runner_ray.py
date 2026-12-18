"""Exécution parallèle de simulations (F20).

[Cours Architectures — Ray Tasks, scripts `test_seq.py` et `test_ray.py`] Une simulation est une tâche
indépendante : même fonction, lancée l'une après l'autre ou distribuée sur les cœurs avec `@ray.remote`.
Chaque tâche ne dépend que de sa description (scénario, réglages, graine) : le résultat est identique quel
que soit le nombre de processus, ce que vérifie `tests/test_experiments.py`.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from robohive.core.config import load_config

# On laisse des fils libres : l'ordinateur reste utilisable pendant une campagne.
DEFAULT_WORKERS = max(2, min(8, (os.cpu_count() or 4) - 4))


@dataclass(frozen=True)
class Job:
    """Une simulation à exécuter."""

    campaign: str
    label: str
    scenario: str
    seed: int
    overrides: dict[str, Any] = field(default_factory=dict, hash=False)
    series: bool = False  # garder aussi la courbe de la journée


def run_job(job: Job) -> dict[str, Any]:
    """Simule un travail et renvoie ses indicateurs."""
    from robohive.core.engine import WarehouseEngine

    start = time.perf_counter()
    engine = WarehouseEngine(load_config(job.scenario, job.overrides | {"seed": job.seed}))
    try:
        result: dict[str, Any] = engine.run()
    finally:
        engine.bus.close()
    result = {"campagne": job.campaign, "variante": job.label, "scenario": job.scenario, "graine": job.seed,
              **result, "duree_calcul_s": round(time.perf_counter() - start, 2)}
    if job.series:
        result["series"] = engine.metrics.series
    return result


def run_jobs(jobs: list[Job], workers: int = DEFAULT_WORKERS) -> list[dict[str, Any]]:
    """Exécute les travaux, en parallèle avec Ray si `workers` > 1, dans l'ordre donné."""
    if workers <= 1:
        return [run_job(job) for job in jobs]
    import ray

    started_here = not ray.is_initialized()
    if started_here:
        ray.init(num_cpus=workers, include_dashboard=False, log_to_driver=False, logging_level="ERROR")
    try:
        remote = ray.remote(run_job)
        return ray.get([remote.remote(job) for job in jobs])
    finally:
        if started_here:
            ray.shutdown()


def summarize(results: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Moyenne et écart-type par (scénario, variante), dans l'ordre des variantes."""
    grouped = results.groupby(["scenario", "variante"], sort=False)[keys]
    table = grouped.agg(["mean", "std"])
    table.columns = [f"{key}_{'moy' if stat == 'mean' else 'ecart'}" for key, stat in table.columns]
    return table.reset_index()
