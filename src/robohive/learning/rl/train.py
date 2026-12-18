"""Entraîne et compare les politiques de recharge (§7) : programmation dynamique, Q-Learning, DQN.

Les entraînements indépendants (graines, méthodes) sont des tâches Ray exécutées en parallèle.
Sorties : Q-tables et réseau dans `models/`, mesures dans `experiments/results/rl.json` et `rl_courbes.csv`.

Usage : python -m robohive.learning.rl.train
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any

import numpy as np
import pandas as pd

from robohive.core.config import ROOT
from robohive.learning.rl.dynamic_programming import evaluate_policy, policy_iteration, value_iteration
from robohive.learning.rl.environment import ChargingEnv
from robohive.learning.rl.mdp import build_mdp, load_learning, stationary_start
from robohive.learning.rl.q_learning import QLearner, epsilon_at, evaluate_on_env, train_on_env, train_on_mdp
from robohive.learning.rl.store import MODELS, save_q_table

RESULTS = ROOT / "experiments" / "results"
SEEDS = (1, 2, 3)


def from_table(table: np.ndarray):
    """Politique gloutonne d'une Q-table (phase d'évaluation, ε = 0)."""
    best = table.argmax(axis=1)
    return lambda env: int(best[env.state])


def fixed_threshold():
    """E0 : charger à 20 %, jusqu'à 100 %."""
    memory = {"charging": False}

    def choose(env: ChargingEnv) -> int:
        if env.battery.soc <= 20:
            memory["charging"] = True
        elif env.battery.soc >= 99:
            memory["charging"] = False
        return int(memory["charging"])
    return choose


def solve(gamma: float) -> dict[str, Any]:
    """Résout le MDP des deux façons et évalue la politique sur des journées réalistes."""
    mdp = build_mdp(gamma)
    by_value, by_policy = value_iteration(mdp), policy_iteration(mdp)
    return {"gamma": gamma, "iterations_valeur": by_value.iterations, "iterations_politique": by_policy.iterations,
            "politiques_identiques": bool(np.array_equal(by_value.policy, by_policy.policy)),
            "Q": by_value.Q, **evaluate_on_env(from_table(by_value.Q))}


def converge(seed: int) -> list[dict[str, float]]:
    """Q-Learning sur des tirages du MDP : s'approche-t-il de la solution exacte ?"""
    mdp = build_mdp()
    start, exact = stationary_start(mdp), value_iteration(mdp)
    learner = QLearner(mdp.gamma, seed=seed)
    snapshots = train_on_mdp(learner, mdp, 1_000_000, lambda p: epsilon_at(p, 1.0, 0.1, 0.7), seed, every=50_000)
    return [{"graine": seed, "essais": step, "part_de_l_optimum": float(start @ evaluate_policy(mdp, policy)
                                                                         / (start @ exact.V)),
             "actions_identiques": float((policy == exact.policy).mean())} for step, policy in snapshots]


def learn(seed: int) -> dict[str, Any]:
    """Q-Learning sur l'environnement réaliste, modèle inconnu."""
    cfg = load_learning()
    q = cfg["q_learning"]
    learner = QLearner(cfg["mdp"]["gamma"], seed=seed)
    returns = train_on_env(learner, q["episodes"],
                           lambda p: epsilon_at(p, q["epsilon_start"], q["epsilon_end"], q["decay_share"]), seed)
    return {"Q": learner.Q, "courbe": returns, **evaluate_on_env(from_table(learner.Q))}


def learn_deep(seed: int) -> dict[str, Any]:
    """DQN sur le même environnement."""
    from robohive.learning.rl.dqn import greedy, train_dqn

    net, returns = train_dqn(seed)
    weights = {k: v.numpy() for k, v in net.state_dict().items()}
    return {"poids": weights, "courbe": returns, **evaluate_on_env(greedy(net))}


def scores(result: dict[str, Any]) -> dict[str, float]:
    """Garde seulement les mesures."""
    return {k: round(v, 3) for k, v in result.items()
            if k in ("recompense", "recompense_ecart", "a_plat_par_jour", "au_travail_pendant_pic")}


def main() -> None:
    """Lance tout en parallèle, enregistre modèles et mesures."""
    import ray

    sys.stdout.reconfigure(encoding="utf-8")
    start = time.perf_counter()
    ray.init(num_cpus=8, include_dashboard=False, log_to_driver=False, logging_level="ERROR")
    deep = [ray.remote(num_cpus=2)(learn_deep).remote(s) for s in SEEDS[:2]]
    tabular = [ray.remote(learn).remote(s) for s in SEEDS]
    theory = [ray.remote(converge).remote(s) for s in SEEDS]
    cfg = load_learning()["mdp"]
    planned = {g: solve(g) for g in cfg["gammas_compared"]}
    tabular, deep, theory = ray.get(tabular), ray.get(deep), ray.get(theory)
    ray.shutdown()

    RESULTS.mkdir(parents=True, exist_ok=True)
    # Graine retenue : celle du milieu, ni la plus chanceuse ni la moins bonne.
    chosen = sorted(tabular, key=lambda r: r["recompense"])[len(tabular) // 2]
    save_q_table("programmation_dynamique", planned[cfg["gamma"]]["Q"])
    save_q_table("q_learning", chosen["Q"])
    np.savez_compressed(MODELS / "dqn.npz", **max(deep, key=lambda r: r["recompense"])["poids"])
    np.savez_compressed(RESULTS / "rl_politiques.npz", **{f"gamma_{g}": planned[g]["Q"] for g in planned},
                        q_learning=chosen["Q"])
    pd.DataFrame([row for rows in theory for row in rows]).to_csv(RESULTS / "rl_convergence.csv", index=False)
    curves = [{"methode": name, "graine": i + 1, "journee": day, "recompense": round(value, 2)}
              for name, runs in (("Q-Learning", tabular), ("DQN", deep)) for i, run in enumerate(runs)
              for day, value in enumerate(run["courbe"])]
    pd.DataFrame(curves).to_csv(RESULTS / "rl_courbes.csv", index=False)
    best = chosen["Q"].argmax(axis=1)
    report = {
        "seuil_20": scores(evaluate_on_env(fixed_threshold())),
        "programmation_dynamique": {str(g): scores(r) | {k: r[k] for k in (
            "iterations_valeur", "iterations_politique", "politiques_identiques")} for g, r in planned.items()},
        "q_learning": [scores(r) for r in tabular], "dqn": [scores(r) for r in deep],
        "accord_ql_pd": round(float((best == planned[cfg["gamma"]]["Q"].argmax(axis=1)).mean()), 3)}
    (RESULTS / "rl.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"Terminé en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
