"""Séquentiel contre Ray : le même travail, avec de plus en plus de processus (F20).

[Cours — `test_seq.py` et `test_ray.py`] Reprend la comparaison du cours avec de vraies simulations à la place des
`time.sleep(1)`. On chronomètre séparément le **démarrage** (lancer les processus, importer les bibliothèques), payé
une seule fois, et le **calcul**. Le premier domine sur un petit lot, il devient négligeable sur une longue campagne.

Usage : python -m robohive.experiments.benchmark
"""

from __future__ import annotations

import sys
import time

import pandas as pd

from robohive.core.config import ROOT
from robohive.experiments.runner_ray import Job, run_job, run_jobs

N_JOBS = 16
WORKERS = [1, 2, 4, 8]


def start_ray(workers: int) -> float:
    """Démarre Ray et fait travailler chaque processus une première fois ; renvoie la durée."""
    import ray

    start = time.perf_counter()
    ray.init(num_cpus=workers, include_dashboard=False, log_to_driver=False, logging_level="ERROR")

    def warm_up(index: int) -> int:
        """Importe le moteur, et dure assez pour que chaque processus reçoive une tâche."""
        import robohive.core.engine  # noqa: F401

        time.sleep(1)
        return index

    ray.get([ray.remote(warm_up).remote(i) for i in range(workers)])
    return time.perf_counter() - start


def main() -> None:
    """Chronomètre le même lot pour chaque nombre de processus."""
    import ray

    sys.stdout.reconfigure(encoding="utf-8")
    jobs = [Job("benchmark", "pic", "pic_energie", seed) for seed in range(1, N_JOBS + 1)]
    run_job(jobs[0])  # les imports du processus principal ne doivent pas compter dans la mesure séquentielle
    rows, reference = [], None
    for workers in WORKERS:
        startup = start_ray(workers) if workers > 1 else 0.0
        start = time.perf_counter()
        results = run_jobs(jobs, workers)
        duration = time.perf_counter() - start
        if workers > 1:
            ray.shutdown()
        packed = [r["commandes_emballees"] for r in results]
        reference = reference or packed
        if packed != reference:
            raise RuntimeError("Le nombre de processus a changé les résultats")
        rows.append({"processus": workers, "demarrage_s": round(startup, 1), "duree_s": round(duration, 1),
                     "acceleration": round(rows[0]["duree_s"] / duration if rows else 1.0, 2)})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(ROOT / "experiments" / "results" / "ray_benchmark.csv", index=False)


if __name__ == "__main__":
    main()
