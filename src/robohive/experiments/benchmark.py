"""Séquentiel contre Ray : le même travail, avec de plus en plus de processus (F20).

[Cours — `test_seq.py` et `test_ray.py`] Reprend la comparaison du cours avec de vraies simulations à la place des
`time.sleep(1)`. L'accélération reste sous l'idéal : démarrer Ray a un coût, et un processeur de portable ralentit
quand tous ses cœurs travaillent.

Usage : python -m robohive.experiments.benchmark
"""

from __future__ import annotations

import sys
import time

import pandas as pd

from robohive.core.config import ROOT
from robohive.experiments.runner_ray import Job, run_jobs

N_JOBS = 16
WORKERS = [1, 2, 4, 8]


def main() -> None:
    """Chronomètre le même lot pour chaque nombre de processus."""
    sys.stdout.reconfigure(encoding="utf-8")
    jobs = [Job("benchmark", "pic", "pic_energie", seed) for seed in range(1, N_JOBS + 1)]
    rows, reference = [], None
    for workers in WORKERS:
        start = time.perf_counter()
        results = run_jobs(jobs, workers)
        duration = time.perf_counter() - start
        packed = [r["commandes_emballees"] for r in results]
        reference = reference or packed
        if packed != reference:
            raise RuntimeError("Le nombre de processus a changé les résultats")
        rows.append({"processus": workers, "duree_s": round(duration, 1),
                     "acceleration": round(rows[0]["duree_s"] / duration if rows else 1.0, 2)})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(ROOT / "experiments" / "results" / "ray_benchmark.csv", index=False)


if __name__ == "__main__":
    main()
