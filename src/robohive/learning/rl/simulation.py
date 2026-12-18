"""Q-Learning dans l'entrepôt complet (§7.3) : douze robots, de vraies commandes, de vrais embouteillages.

Ici personne ne connaît les transitions : elles dépendent du trafic, des enchères et des autres robots. Toutes les dix
minutes simulées, chaque robot observe son état, reçoit la récompense des dix minutes écoulées, met à jour la
Q-table et choisit sa consigne. Différence essentielle avec le MDP : « travailler » ne rapporte que si une mission
est réellement en cours. Quand il n'y a rien à faire, aller se charger ne fait donc perdre aucun travail.

L'apprentissage part de la solution de la programmation dynamique (transfert) puis la corrige par l'expérience.
"""

from __future__ import annotations

import numpy as np

from robohive.core.config import load_config
from robohive.core.engine import WarehouseEngine
from robohive.energy.policies import EnergyContext, EnergyDecision, EnergyPolicy
from robohive.learning.rl.mdp import CHARGE, WAIT, demand_level, load_learning, state_index
from robohive.learning.rl.q_learning import QLearner


class CommandedPolicy(EnergyPolicy):
    """Exécute la consigne décidée par l'apprenant pour chaque robot."""

    name = "apprentissage"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.orders: dict[str, int] = {}

    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        """Applique la consigne en cours."""
        order = self.orders.get(ctx.robot)
        if order == CHARGE and soc < 99:
            return EnergyDecision("charge", 100.0, "consigne d'apprentissage")
        return EnergyDecision("wait" if order == WAIT else "work")

    def keep_charging(self, soc: float, target: float, ctx: EnergyContext) -> bool:
        return soc < 99.5 and self.orders.get(ctx.robot) == CHARGE


def simulate_day(table: np.ndarray, scenario: str, seed: int, epsilon: float) -> tuple[np.ndarray, np.ndarray, float]:
    """Une journée d'apprentissage. Renvoie (Q-table locale, visites, récompense moyenne par décision)."""
    cfg = load_learning()
    reward_cfg = cfg["mdp"]
    learner = QLearner(reward_cfg["gamma"], alpha=cfg["simulation"]["alpha"], seed=seed, table=table)
    engine = WarehouseEngine(load_config(scenario, {"seed": 1000 + seed}))
    engine.energy_policy = policy = CommandedPolicy(engine.config.energy)
    period = engine.clock.ticks(reward_cfg["step_minutes"])
    memory: dict[str, tuple[int, int, int, int, bool]] = {}  # état, action, occupé, charge, pic
    total, decisions = 0.0, 0
    flat: set[str] = set()
    while not engine.finished:
        if engine.tick % period == 0:
            for robot in engine.robots.values():
                if robot.broken and robot.name in flat:
                    continue  # la pénalité a été comptée ; on reprend après la réparation
                ctx = engine.energy_context(robot)
                state = state_index(robot.battery.soc, ctx.demand_now, ctx.demand_peak, ctx.offpeak_price, ctx.queue)
                if robot.name in memory:
                    before, action, busy, charged, peak = memory[robot.name]
                    level = demand_level(ctx.demand_now, ctx.demand_peak)
                    reward = reward_cfg["served_value"][level] * (robot.busy_ticks - busy) / period
                    share = (robot.charge_ticks - charged) / period
                    reward += share * reward_cfg["electricity"][int(ctx.offpeak_price)]
                    if peak and action != 0:
                        reward += reward_cfg["unavailable_in_peak"]
                    if robot.broken:
                        reward += reward_cfg["flat_battery"]
                    learner.learn(before, action, reward, state)
                    total, decisions = total + reward, decisions + 1
                if robot.broken:
                    flat.add(robot.name)
                    memory.pop(robot.name, None)
                    continue
                flat.discard(robot.name)
                action = learner.act(state, epsilon)
                policy.orders[robot.name] = action
                in_peak = demand_level(ctx.demand_now, ctx.demand_peak) == 3
                memory[robot.name] = (state, action, robot.busy_ticks, robot.charge_ticks, in_peak)
        engine.step()
    return learner.Q, learner.visits, total / max(1, decisions)
