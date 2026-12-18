"""Ligne de commande : lancer un scénario sans interface et afficher ses indicateurs.

Exemples :
    python -m robohive.cli run journee_type --seed 3 --set allocation.strategy=fifo
    python -m robohive.cli list
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from robohive.core.config import list_scenarios, load_config


def parse_overrides(items: list[str]) -> dict[str, Any]:
    """Transforme `a.b=valeur` en dictionnaire imbriqué."""
    result: dict[str, Any] = {}
    for item in items:
        path, _, value = item.partition("=")
        node = result
        *parents, leaf = path.split(".")
        for key in parents:
            node = node.setdefault(key, {})
        node[leaf] = yaml.safe_load(value)
    return result


def run(args: argparse.Namespace) -> None:
    """Exécute un scénario et affiche les KPI."""
    from robohive.core.engine import WarehouseEngine

    overrides = parse_overrides(args.set) | {"seed": args.seed}
    engine = WarehouseEngine(load_config(args.scenario, overrides))
    start = time.perf_counter()
    try:
        summary = engine.run(args.hours)
    finally:
        engine.bus.close()
    elapsed = time.perf_counter() - start
    print(f"{args.scenario} : {engine.tick} pas en {elapsed:.1f} s ({1000 * elapsed / max(1, engine.tick):.2f} ms/pas)")
    for name, value in summary.items():
        print(f"  {name:28s} {value}")
    if args.out:
        Path(args.out).write_text(json.dumps({"kpi": summary, "series": engine.metrics.series}), encoding="utf-8")


def spade_demo(args: argparse.Namespace) -> None:
    """Courte simulation dont tous les messages passent par de vrais agents SPADE."""
    args.scenario, args.set, args.hours, args.out = "panne_robot", ["bus=spade", "fleet.n_robots=8"], 1.0, None
    run(args)


def main() -> None:
    """Point d'entrée."""
    sys.stdout.reconfigure(encoding="utf-8")  # accents corrects dans la console Windows
    parser = argparse.ArgumentParser(prog="robohive")
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run", help="simule un scénario")
    runner.add_argument("scenario")
    runner.add_argument("--seed", type=int, default=1)
    runner.add_argument("--hours", type=float)
    runner.add_argument("--set", action="append", default=[], metavar="cle=valeur")
    runner.add_argument("--out")
    runner.set_defaults(func=run)
    listing = commands.add_parser("list", help="liste les scénarios")
    listing.set_defaults(func=lambda _: print("\n".join(list_scenarios())))
    demo = commands.add_parser("spade-demo", help="démonstration avec agents SPADE")
    demo.add_argument("--seed", type=int, default=1)
    demo.set_defaults(func=spade_demo)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
