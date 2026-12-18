"""Campagnes de mesures (§9.2) : chaque couple stratégie × scénario est joué sur plusieurs graines.

Même graine = même flux de commandes : deux stratégies sont donc comparées sur les mêmes journées.
Les campagnes sont décrites dans `configs/experiments/*.yaml`. Sorties, dans `experiments/results/` :
`<campagne>.csv` (une ligne par simulation), `<campagne>_resume.csv` (moyenne et écart-type) et, si la
campagne demande les courbes, `<campagne>_series.csv`.

Usage : python -m robohive.experiments.campaigns all|<nom> ... [--seeds 8] [--workers 8]
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any

import pandas as pd

from robohive.core.config import CONFIGS, ROOT, deep_merge, read_yaml
from robohive.experiments.runner_ray import DEFAULT_WORKERS, Job, run_jobs, summarize

RESULTS = ROOT / "experiments" / "results"
META = ["campagne", "variante", "scenario", "graine"]


def list_campaigns() -> list[str]:
    """Campagnes décrites dans la configuration."""
    return sorted(p.stem for p in (CONFIGS / "experiments").glob("*.yaml"))


def make_jobs(name: str, seeds: int | None = None) -> list[Job]:
    """Déplie une campagne : scénarios × variantes × graines."""
    spec: dict[str, Any] = read_yaml(CONFIGS / "experiments" / f"{name}.yaml")
    count = seeds or spec.get("seeds", 8)
    common = spec.get("common", {})
    return [Job(name, label, scenario, seed, deep_merge(common, extra or {}), spec.get("series", False))
            for scenario in spec["scenarios"] for label, extra in spec["variants"].items()
            for seed in range(1, count + 1)]


def save(name: str, rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Enregistre les résultats d'une campagne et renvoie son résumé."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    curves = [{**{k: row[k] for k in META}, **point} for row in rows for point in row.pop("series", [])]
    if curves:
        pd.DataFrame(curves).to_csv(RESULTS / f"{name}_series.csv", index=False)
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS / f"{name}.csv", index=False)
    keys = [c for c in table.columns if c not in META]
    summary = summarize(table, keys).round(4)
    summary.to_csv(RESULTS / f"{name}_resume.csv", index=False)
    return summary


def main() -> None:
    """Point d'entrée."""
    sys.stdout.reconfigure(encoding="utf-8")  # accents corrects dans la console Windows
    parser = argparse.ArgumentParser(description="Campagnes de mesures RoboHive")
    parser.add_argument("names", nargs="+", choices=[*list_campaigns(), "all"])
    parser.add_argument("--seeds", type=int)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    args = parser.parse_args()
    names = list_campaigns() if "all" in args.names else args.names
    jobs = {name: make_jobs(name, args.seeds) for name in names}
    start = time.perf_counter()
    rows = run_jobs([job for group in jobs.values() for job in group], args.workers)
    for name in names:
        shown = read_yaml(CONFIGS / "experiments" / f"{name}.yaml")["kpis"]
        summary = save(name, [row for row in rows if row["campagne"] == name])
        print(f"\n== {name}")
        print(summary[["scenario", "variante", *[f"{k}_moy" for k in shown]]].to_string(index=False))
    print(f"\n{len(rows)} simulations en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
