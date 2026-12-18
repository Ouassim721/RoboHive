"""Programmation dynamique : résoudre le MDP quand son modèle est connu (§7.2).

[Cours ch. 3 — équation d'optimalité de Bellman]
    V*(s) = max_a [ R(s,a) + γ Σ_s' P(s'|s,a) V*(s') ]

- **Value Iteration** : appliquer cette équation en boucle. Chaque passage multiplie l'erreur par au plus γ
  (contraction), donc la convergence est garantie.
- **Policy Iteration** : alterner *évaluation* exacte de la politique courante, par résolution du système linéaire
  (I − γ P_π) V = R_π, et *amélioration* gloutonne. Très peu d'itérations, mais chacune est plus coûteuse.

Les deux méthodes doivent aboutir à la même politique : `tests/test_rl.py` le vérifie.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from robohive.learning.rl.mdp import MDP


@dataclass
class Solution:
    """Résultat d'une résolution."""

    V: np.ndarray
    Q: np.ndarray
    policy: np.ndarray
    iterations: int
    history: list[float]  # plus grande variation de V à chaque itération


def action_values(mdp: MDP, V: np.ndarray) -> np.ndarray:
    """Q(s,a) = R(s,a) + γ Σ_s' P(s'|s,a) V(s')."""
    return mdp.R + mdp.gamma * np.einsum("ast,t->sa", mdp.P, V)


def value_iteration(mdp: MDP, tolerance: float = 1e-8) -> Solution:
    """Itère l'équation de Bellman jusqu'à ce que V ne bouge plus."""
    V, history = np.zeros(mdp.R.shape[0]), []
    while not history or history[-1] > tolerance:
        updated = action_values(mdp, V).max(axis=1)
        history.append(float(np.abs(updated - V).max()))
        V = updated
    Q = action_values(mdp, V)
    return Solution(V, Q, Q.argmax(axis=1), len(history), history)


def evaluate_policy(mdp: MDP, policy: np.ndarray) -> np.ndarray:
    """Valeur exacte d'une politique déterministe : solution de (I − γ P_π) V = R_π."""
    states = np.arange(len(policy))
    return np.linalg.solve(np.eye(len(policy)) - mdp.gamma * mdp.P[policy, states], mdp.R[states, policy])


def policy_iteration(mdp: MDP) -> Solution:
    """Alterne évaluation et amélioration jusqu'à une politique stable."""
    policy, history, V = np.zeros(mdp.R.shape[0], dtype=int), [], np.zeros(mdp.R.shape[0])
    while True:
        updated = evaluate_policy(mdp, policy)
        history.append(float(np.abs(updated - V).max()))
        V, Q = updated, action_values(mdp, updated)
        # On ne change d'action que pour un gain réel : deux actions équivalentes feraient boucler l'algorithme.
        better = np.where(Q.max(axis=1) > Q[np.arange(len(policy)), policy] + 1e-10, Q.argmax(axis=1), policy)
        if np.array_equal(better, policy):
            return Solution(V, Q, policy, len(history), history)
        policy = better
