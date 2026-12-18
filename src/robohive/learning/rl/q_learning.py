"""Q-Learning tabulaire : apprendre quand le modèle est inconnu (§7.3, prolongement du TP).

[Cours ch. 1 et TP Q-Learning]
    Q(s,a) ← Q(s,a) + α [ r + γ max_a' Q(s',a') − Q(s,a) ]

- α : part de l'erreur corrigée à chaque essai. Le TP prend 0,1 constant ; ici α **décroît** avec le nombre de visites
  de (s,a), condition théorique de convergence. Mesuré : à γ = 0,97, α constant apprend une politique moins bonne ;
- γ : importance du futur (voir `mdp.py`) ;
- politique **ε-greedy** : avec une probabilité ε on explore au hasard, sinon on exploite ce que l'on sait.
  ε décroît : beaucoup d'exploration au début, presque plus à la fin ;
- **deux phases séparées**, comme dans le TP : apprentissage (ε > 0, Q modifiée), puis évaluation (ε = 0, Q figée).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from robohive.learning.rl.environment import ChargingEnv
from robohive.learning.rl.mdp import MDP, N_ACTIONS, N_STATES, load_learning, stationary_start


class QLearner:
    """Q-table et sa règle de mise à jour."""

    def __init__(self, gamma: float, alpha: float | None = None, seed: int = 0, table: np.ndarray | None = None
                 ) -> None:
        """`alpha=None` : α décroissant avec les visites ; sinon α constant."""
        cfg = load_learning()["q_learning"]
        self.floor, self.half = cfg["alpha_floor"], cfg["alpha_visits"]
        self.alpha, self.gamma = alpha, gamma
        self.Q = np.zeros((N_STATES, N_ACTIONS)) if table is None else table.copy()
        self.visits = np.zeros_like(self.Q)
        self.rng = np.random.default_rng(seed)

    def act(self, state: int, epsilon: float) -> int:
        """Choix ε-greedy."""
        if self.rng.random() < epsilon:
            return int(self.rng.integers(N_ACTIONS))
        return int(np.argmax(self.Q[state]))

    def learn(self, state: int, action: int, reward: float, following: int) -> float:
        """Mise à jour de Bellman sur une transition observée. Renvoie l'erreur de différence temporelle."""
        alpha = self.alpha or max(self.floor, 1 / (1 + self.visits[state, action] / self.half))
        error = reward + self.gamma * self.Q[following].max() - self.Q[state, action]
        self.Q[state, action] += alpha * error
        self.visits[state, action] += 1
        return float(error)


def epsilon_at(progress: float, start: float, end: float, share: float = 1.0) -> float:
    """Décroissance linéaire de `start` à `end` pendant une part `share` de l'apprentissage."""
    return max(end, start - (start - end) * progress / share)


def train_on_env(learner: QLearner, episodes: int, epsilon: Callable[[float], float], seed: int = 0) -> list[float]:
    """Phase d'apprentissage sur `episodes` journées. Renvoie la récompense totale de chacune."""
    env, returns = ChargingEnv(seed), []
    for episode in range(episodes):
        state, done, total, eps = env.reset(), False, 0.0, epsilon(episode / episodes)
        while not done:
            action = learner.act(state, eps)
            following, reward, done = env.step(action)
            # Minuit n'est pas une fin : la journée suivante commence dans l'état atteint.
            learner.learn(state, action, reward, following)
            state, total = following, total + reward
        returns.append(total)
    return returns


def train_on_mdp(learner: QLearner, mdp: MDP, steps: int, epsilon: Callable[[float], float], seed: int = 0,
                 every: int = 10_000) -> list[tuple[int, np.ndarray]]:
    """Q-Learning sur des transitions tirées du MDP lui-même, sans lui montrer P ni R.

    Sert à vérifier la théorie : avec assez d'essais et un α décroissant, la Q-table tend vers la solution de la
    programmation dynamique. Renvoie des copies régulières de la politique.
    """
    rng = np.random.default_rng(seed)
    cumulative = mdp.P.cumsum(axis=2)
    state, snapshots = int(rng.choice(N_STATES, p=stationary_start(mdp))), []
    for step in range(1, steps + 1):
        # Redémarrage occasionnel dans un état quelconque : sans lui, certains états ne seraient presque jamais vus.
        if rng.random() < 0.02:
            state = int(rng.integers(N_STATES))
        action = learner.act(state, epsilon(step / steps))
        following = min(N_STATES - 1, int(np.searchsorted(cumulative[action, state], rng.random())))
        learner.learn(state, action, float(mdp.R[state, action]), following)
        state = following
        if step % every == 0:
            snapshots.append((step, learner.Q.argmax(axis=1)))
    return snapshots


def evaluate_on_env(choose: Callable[[ChargingEnv], int], episodes: int = 200, seed: int = 10_000
                    ) -> dict[str, float]:
    """Phase d'évaluation, ε = 0 : mêmes journées pour toutes les politiques comparées."""
    env = ChargingEnv(seed)
    totals, flats, peak_ready = [], 0, []
    for episode in range(episodes):
        env.rng = np.random.default_rng([seed, episode])
        env.reset()
        done, total = False, 0.0
        while not done:
            in_peak = env.demand[env.t] >= env.sim.energy.peak_ratio
            action = choose(env)
            if in_peak:
                peak_ready.append(action == 0)
            _, reward, done = env.step(action)
            total += reward
        totals.append(total)
        flats += env.flats
    return {"recompense": float(np.mean(totals)), "recompense_ecart": float(np.std(totals)),
            "a_plat_par_jour": flats / episodes, "au_travail_pendant_pic": float(np.mean(peak_ready))}
