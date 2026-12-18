"""Environnement d'entraînement rapide : un robot, sa batterie réelle et une journée de demande (§7.3).

[Cours ch. 1 — boucle agent-environnement : état, action, récompense]

Contrairement au MDP, la batterie est ici **continue** et suit le vrai modèle de recharge (`energy/battery.py`),
les pics ont une heure et une durée, et le tarif suit l'horloge. L'agent ne connaît pas ces règles : il doit
apprendre de ses essais. Une journée compte 144 décisions de dix minutes.
"""

from __future__ import annotations

import numpy as np

from robohive.core.config import SimConfig
from robohive.energy.battery import Battery
from robohive.energy.tariffs import is_offpeak
from robohive.learning.rl.mdp import CHARGE, WORK, load_learning, state_index
from robohive.orders.generator import hourly_profile

LOOKAHEAD_HOURS = 2.5


class ChargingEnv:
    """Journée d'un robot ; `step(action)` renvoie (état, récompense, fin)."""

    def __init__(self, seed: int = 0) -> None:
        self.rng = np.random.default_rng(seed)
        self.cfg = load_learning()["mdp"]
        self.sim = SimConfig()
        self.hours_per_step = self.cfg["step_minutes"] / 60
        self.length = int(24 / self.hours_per_step)
        self.ticks = int(self.cfg["step_minutes"] * 60 / self.sim.tick_seconds)
        self.profile = hourly_profile()
        # Trois quarts du temps en déplacement (à moitié chargé), un quart en manipulation.
        probe = Battery(self.sim.battery, 100.0)
        for i in range(self.ticks):
            probe.drain(moved=i % 4 != 0, loaded=i % 8 < 4, working=True)
        self.work_drain = 100.0 - probe.soc
        self.queue_p = np.cumsum(self.cfg["queue_transition"], axis=1)
        self.reset()

    def reset(self) -> int:
        """Nouvelle journée : batterie, pics et file tirés au hasard."""
        hours = np.arange(self.length + 1) * self.hours_per_step
        self.demand = np.interp(hours, np.arange(25), np.append(self.profile, self.profile[0]))
        for _ in range(int(self.rng.integers(0, 3))):
            start, duration, factor = self.rng.uniform(7, 20), self.rng.uniform(1, 2.5), self.rng.uniform(1.8, 4)
            self.demand[(hours >= start) & (hours < start + duration)] *= factor
        self.battery = Battery(self.sim.battery, float(self.rng.uniform(30, 95)))
        self.t, self.queue, self.flats, self.served = 0, 0, 0, 0.0
        return self.state

    @property
    def hour(self) -> float:
        """Heure de la journée simulée."""
        return self.t * self.hours_per_step

    def _peak(self) -> tuple[float, float]:
        """Plus forte demande à venir dans l'horizon, et délai en heures."""
        ahead = self.demand[self.t:self.t + int(LOOKAHEAD_HOURS / self.hours_per_step) + 1]
        best = int(np.argmax(ahead))
        return float(ahead[best]), best * self.hours_per_step

    @property
    def state(self) -> int:
        """État discret, pour les méthodes à table."""
        return state_index(self.battery.soc, self.demand[self.t], self._peak()[0],
                           is_offpeak(self.hour, self.sim.energy), self.queue)

    @property
    def observation(self) -> np.ndarray:
        """État continu, pour le DQN : batterie exacte, prévision chiffrée, délai avant le pic, tarif, file."""
        peak, delay = self._peak()
        return np.array([self.battery.soc / 100, self.demand[self.t] / 3, peak / 3, delay / LOOKAHEAD_HOURS,
                         float(is_offpeak(self.hour, self.sim.energy)), self.queue / 2], dtype=np.float32)

    def step(self, action: int) -> tuple[int, float, bool]:
        """Joue dix minutes."""
        cfg, demand, offpeak = self.cfg, self.demand[self.t], is_offpeak(self.hour, self.sim.energy)
        in_peak, flat = demand >= self.sim.energy.peak_ratio, False
        if action == WORK:
            self.battery.soc = max(0.0, self.battery.soc - self.work_drain)
            value = cfg["served_value"]
            reward = value[3] if in_peak else value[1] if demand >= 0.7 else value[0]
            self.served += demand
        else:
            reward = cfg["unavailable_in_peak"] if in_peak else 0.0
            if action == CHARGE and self.rng.random() >= cfg["queue_wait"][self.queue]:
                for _ in range(self.ticks):
                    self.battery.charge()
                reward += cfg["electricity"][int(offpeak)]
            else:
                self.battery.soc = max(0.0, self.battery.soc - self.ticks * self.sim.battery.drain_idle)
        if self.battery.empty:
            flat = True
            self.flats += 1
            self.battery.soc = cfg["rescue_soc"]
        self.queue = int(np.searchsorted(self.queue_p[self.queue], self.rng.random()))
        self.t += 1
        return self.state, reward + flat * cfg["flat_battery"], self.t >= self.length
