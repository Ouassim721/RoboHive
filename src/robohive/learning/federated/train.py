"""Apprentissage fédéré de la recharge (F15) : seul dans son coin, ou ensemble ?

1. **Comparaison** : douze robots ont chacun peu d'expérience. Indépendants, ils n'utilisent que la leur ; fédérés,
   ils envoient leur Q-table au Parameter Server à chaque tour et repartent de la moyenne.
2. **Dans l'entrepôt complet** : huit entrepôts simulés en parallèle (tâches Ray) jouent le rôle des participants ; la
   Q-table obtenue est celle de la politique E3 « fédérée ».

Usage : python -m robohive.learning.federated.train
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd

from robohive.core.config import ROOT
from robohive.learning.federated.parameter_server import ParameterServer, make_server
from robohive.learning.rl.mdp import N_ACTIONS, N_STATES, load_learning
from robohive.learning.rl.q_learning import QLearner, epsilon_at, evaluate_on_env, train_on_env
from robohive.learning.rl.store import load_q_table, save_q_table

RESULTS = ROOT / "experiments" / "results"


def mean_reward(tables: list[np.ndarray]) -> float:
    """Récompense moyenne des politiques gloutonnes (mêmes journées de test pour toutes)."""
    results = []
    for table in tables:
        best = table.argmax(axis=1)
        results.append(evaluate_on_env(lambda env, best=best: int(best[env.state]), episodes=20)["recompense"])
    return float(np.mean(results))


def compare(share: bool, seed: int) -> list[dict]:
    """Joue tous les tours avec ou sans mise en commun."""
    cfg = load_learning()
    f, gamma = cfg["federated"], cfg["mdp"]["gamma"]
    server = ParameterServer(np.zeros((N_STATES, N_ACTIONS)))
    robots = [QLearner(gamma, seed=100 * seed + i) for i in range(f["robots"])]
    rows = []
    for turn in range(f["rounds"]):
        for i, robot in enumerate(robots):
            if share:
                robot.Q = server.pull().copy()
            before = robot.visits.copy()
            epsilon = epsilon_at(turn / f["rounds"], 1.0, 0.05, 0.7)
            train_on_env(robot, f["episodes_per_round"], lambda _, e=epsilon: e, seed=10_000 * seed + 100 * turn + i)
            if share:
                server.push(robot.Q, robot.visits - before)
        if share:
            server.aggregate()
        if turn % 4 == 3:
            tables = [server.pull()] if share else [r.Q for r in robots[:4]]
            rows.append({"mode": "fédéré" if share else "indépendant", "graine": seed,
                         "journees_par_robot": (turn + 1) * f["episodes_per_round"], "recompense": mean_reward(tables)})
    return rows


def train_in_warehouse() -> list[dict]:
    """Tours synchrones : PULL, une journée simulée par participant, PUSH, agrégation."""
    import ray

    from robohive.learning.rl.simulation import simulate_day

    cfg = load_learning()["simulation"]
    server = make_server(load_q_table("programmation_dynamique"))

    @ray.remote
    def participant(scenario: str, seed: int, epsilon: float) -> float:
        table, visits, reward = simulate_day(ray.get(server.pull.remote()), scenario, seed, epsilon)
        ray.get(server.push.remote(table, visits))
        return reward

    history = []
    for turn in range(cfg["rounds"]):
        epsilon = epsilon_at(turn / cfg["rounds"], cfg["epsilon_start"], cfg["epsilon_end"])
        names = cfg["scenarios"]
        rewards = ray.get([participant.remote(names[i % len(names)], turn * 100 + i, epsilon)
                           for i in range(cfg["days_per_round"])])
        ray.get(server.aggregate.remote())
        history.append({"tour": turn + 1, "epsilon": round(epsilon, 3),
                        "recompense_par_decision": float(np.mean(rewards))})
        print(history[-1], flush=True)
    save_q_table("federe", ray.get(server.pull.remote()))
    return history


def main() -> None:
    """Comparaison puis entraînement dans l'entrepôt."""
    import ray

    sys.stdout.reconfigure(encoding="utf-8")
    start = time.perf_counter()
    ray.init(num_cpus=8, include_dashboard=False, log_to_driver=False, logging_level="ERROR")
    runs = [ray.remote(compare).remote(share, seed) for seed in (1, 2, 3) for share in (False, True)]
    rows = [row for run in ray.get(runs) for row in run]
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS / "federe.csv", index=False)
    print(table.groupby(["journees_par_robot", "mode"])["recompense"].mean().unstack().round(1))
    print(f"comparaison : {time.perf_counter() - start:.0f} s", flush=True)
    history = train_in_warehouse()
    (RESULTS / "federe_entrepot.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
    ray.shutdown()
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
