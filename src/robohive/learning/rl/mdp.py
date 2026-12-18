"""MDP de la recharge d'un robot (§7.1).

[Cours ch. 2 — Processus de décision markovien (S, A, P, R, γ)]

**S, états** (240) : batterie (10 tranches de 10 %) × demande × tarif (plein, creux) × file à la borne (0, 1, 2+).
    La demande a quatre niveaux, tirés de la prévision : faible, normale, **pic annoncé**, pic en cours. Distinguer
    « annoncé » de « en cours » est ce qui permet d'apprendre à se recharger *avant* le pic.
**A, actions** : travailler, charger, attendre.
**P, transitions** : la batterie baisse en travaillant et monte à la borne ; la demande, le tarif et la file suivent
    chacun une petite chaîne de Markov, indépendante de l'action d'un seul robot.
**R, récompenses** : + travail rendu (plus précieux pendant un pic) ; − électricité ; − indisponibilité pendant un pic ;
    − forte pénalité si la batterie se vide (robot immobilisé, technicien mobilisé).
**γ** = 0,97 : une récompense dans 2 h 30 (quinze décisions) compte encore pour 63 %. Avec γ = 0,9, la valeur du
    TP, elle ne compterait que pour 21 % : le robot ne verrait pas l'intérêt de se charger avant un pic annoncé.
    L'effet de γ est mesuré par `learning/rl/train.py` et dessiné dans le rapport du Sprint 6.

**Propriété de Markov** : l'avenir ne dépend que de l'état présent. C'est une approximation : dans l'entrepôt, la
durée déjà écoulée d'un pic ou la position du robot comptent aussi, mais ne sont pas dans l'état. C'est une raison pour
laquelle la politique optimale de ce modèle peut différer de celle apprise dans la simulation complète.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np

from robohive.core.config import CONFIGS, read_yaml

ACTIONS = ("travailler", "charger", "attendre")
WORK, CHARGE, WAIT = range(3)
DEMANDS = ("faible", "normale", "pic annoncé", "pic en cours")
SHAPE = (10, 4, 2, 3)  # batterie, demande, tarif, file
N_STATES, N_ACTIONS = int(np.prod(SHAPE)), len(ACTIONS)


def load_learning() -> dict:
    """Paramètres d'apprentissage (configs/learning.yaml)."""
    return read_yaml(CONFIGS / "learning.yaml")


def demand_level(now: float, peak: float, peak_ratio: float = 1.35) -> int:
    """Niveau de demande à partir de la prévision (valeurs relatives à la moyenne de la journée)."""
    if now >= peak_ratio:
        return 3
    if peak >= peak_ratio and peak > 1.15 * now:
        return 2
    return 0 if now < 0.7 else 1


def encode(battery: int, demand: int, tariff: int, queue: int) -> int:
    """Numéro d'un état à partir de ses quatre composantes."""
    return ((battery * SHAPE[1] + demand) * SHAPE[2] + tariff) * SHAPE[3] + queue


def state_index(soc: float, demand_now: float, demand_peak: float, offpeak: bool, queue: int) -> int:
    """État discret correspondant à une situation réelle."""
    return encode(min(9, int(soc // 10)), demand_level(demand_now, demand_peak), int(offpeak), min(2, max(0, queue)))


@dataclass(frozen=True)
class MDP:
    """Modèle complet : `P[a, s, s']` probabilités de transition, `R[s, a]` récompense moyenne."""

    P: np.ndarray
    R: np.ndarray
    gamma: float


def _battery_moves(level: int, action: int, queue: int, cfg: dict) -> list[tuple[int, float, bool]]:
    """Tranches de batterie atteignables : (tranche, probabilité, batterie vidée ?).

    La batterie réelle est continue. Une variation de d % déplace d'une tranche de 10 % avec la probabilité
    d/10 : en moyenne, la consommation est exacte.
    """
    if action == CHARGE:
        wait = cfg["queue_wait"][queue]
        whole, part = divmod(cfg["charge_gain"][level] / 10, 1)
        moves = [(min(9, level + int(whole)), (1 - wait) * (1 - part), False),
                 (min(9, level + int(whole) + 1), (1 - wait) * part, False), (level, wait, False)]
        return [m for m in moves if m[1] > 0]
    down = cfg["work_drain" if action == WORK else "wait_drain"] / 10
    if level == 0:
        return [(int(cfg["rescue_soc"] // 10), down, True), (0, 1 - down, False)]
    return [(level - 1, down, False), (level, 1 - down, False)]


@lru_cache(maxsize=8)
def build_mdp(gamma: float | None = None) -> MDP:
    """Construit P et R à partir de la configuration."""
    cfg = load_learning()["mdp"]
    P = np.zeros((N_ACTIONS, N_STATES, N_STATES))
    R = np.zeros((N_STATES, N_ACTIONS))
    demand_p, tariff_p, queue_p = (np.array(cfg[k]) for k in
                                   ("demand_transition", "tariff_transition", "queue_transition"))
    for battery, demand, tariff, queue in product(*map(range, SHAPE)):
        s = encode(battery, demand, tariff, queue)
        for action in range(N_ACTIONS):
            moves = _battery_moves(battery, action, queue, cfg)
            if action == WORK:
                R[s, action] = cfg["served_value"][demand]
            else:
                charging = 1 - cfg["queue_wait"][queue] if action == CHARGE else 0.0
                R[s, action] = (charging * cfg["electricity"][tariff] + (demand == 3) * cfg["unavailable_in_peak"])
            for level, probability, flat in moves:
                R[s, action] += probability * flat * cfg["flat_battery"]
                for d, t, q in product(range(SHAPE[1]), range(SHAPE[2]), range(SHAPE[3])):
                    P[action, s, encode(level, d, t, q)] += (probability * demand_p[demand, d] * tariff_p[tariff, t]
                                                             * queue_p[queue, q])
    return MDP(P, R, cfg["gamma"] if gamma is None else gamma)


def stationary_start(mdp: MDP) -> np.ndarray:
    """Loi de départ des évaluations : batterie entre 50 et 90 %, demande normale, heures pleines, pas de file."""
    start = np.zeros(N_STATES)
    for battery in range(5, 9):
        start[encode(battery, 1, 0, 0)] = 0.25
    return start
