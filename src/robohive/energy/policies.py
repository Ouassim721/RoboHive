"""Politiques de recharge E0 à E3 (F7), interchangeables (patron Stratégie).

[Cours SMA — proactivité] Un objet attend d'être vide ; un agent **proactif** décide lui-même d'aller se
recharger avant d'en avoir besoin. Les quatre politiques ne diffèrent que par cette anticipation :

- E0 `ThresholdPolicy` : « je recharge à 20 % jusqu'à 100 % » (le problème décrit dans le sujet) ;
- E1 `OpportunisticPolicy` : petites recharges dès que le robot est inactif ;
- E2 `PredictivePolicy` : lit la prévision de commandes, charge **avant** le pic, garde assez de robots ;
- E3 `RLPolicy` : suit la Q-table apprise (voir `learning/rl`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

import numpy as np

from robohive.core.config import EnergyConfig


@dataclass
class EnergyContext:
    """Ce qu'un robot sait au moment de décider (croyances partagées via le tableau noir)."""

    hour: float
    demand_now: float        # demande prévue maintenant / moyenne de la journée
    demand_peak: float       # plus forte demande prévue dans l'horizon / moyenne
    hours_to_peak: float     # délai avant ce maximum
    offpeak_price: bool
    operational: int         # robots en état de marche
    charging: int            # robots en charge, en attente ou en route vers une borne
    queue: int               # attente à la station la plus proche
    open_tasks: int
    robot: str = ""          # nom du robot qui décide (utile aux politiques individuelles)


@dataclass
class EnergyDecision:
    """Décision et justification en clair (affichée dans la bulle d'intention)."""

    action: Literal["work", "charge", "wait"]
    target: float = 100.0
    reason: str = ""


class EnergyPolicy(ABC):
    """Contrat commun des politiques de recharge."""

    name = "base"

    def __init__(self, config: EnergyConfig) -> None:
        self.config = config

    @abstractmethod
    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        """Décision d'un robot libre : travailler, aller charger ou attendre."""

    def keep_charging(self, soc: float, target: float, ctx: EnergyContext) -> bool:
        """Un robot branché doit-il le rester ? Par défaut : oui, jusqu'à sa cible."""
        return soc < target - 0.1


class ThresholdPolicy(EnergyPolicy):
    """E0 : seuil fixe, sans regarder ni l'heure, ni la demande, ni les autres robots."""

    name = "threshold"

    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        if soc <= self.config.threshold:
            reason = f"batterie sous {self.config.threshold:.0f} %"
            return EnergyDecision("charge", self.config.threshold_target, reason)
        return EnergyDecision("work")


class OpportunisticPolicy(EnergyPolicy):
    """E1 : recharge partielle dès que rien ne presse et qu'une borne est libre."""

    name = "opportunistic"

    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        if soc <= self.config.threshold:
            return EnergyDecision("charge", self.config.opportunistic_target, "batterie basse")
        if soc < self.config.opportunistic_below and ctx.open_tasks == 0 and ctx.queue == 0:
            return EnergyDecision("charge", self.config.opportunistic_target, "je profite d'un moment calme")
        return EnergyDecision("work")


class PredictivePolicy(EnergyPolicy):
    """E2 : recharge guidée par la prévision de la demande.

    Règle de disponibilité : `min_available` robots doivent rester opérationnels hors charge. Plus la demande
    actuelle est forte, plus ce minimum est élevé. Seule une batterie vraiment basse permet d'y déroger.
    """

    name = "predictive"

    def min_available(self, ctx: EnergyContext) -> int:
        """Nombre minimal de robots à garder disponibles maintenant."""
        share = self.config.min_available_ratio * min(1.15, 0.45 + 0.55 * ctx.demand_now)
        return int(np.ceil(share * ctx.operational))

    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        cfg = self.config
        if soc <= cfg.threshold:
            in_peak = ctx.demand_now >= cfg.peak_ratio
            # En plein pic, une recharge courte suffit : on revient travailler au plus vite.
            return EnergyDecision("charge", 55.0 if in_peak else 85.0, "batterie basse")
        if ctx.operational - ctx.charging - 1 < self.min_available(ctx):
            return EnergyDecision("work", reason="la flotte a besoin de moi")
        peak_ahead = ctx.demand_peak >= cfg.peak_ratio and ctx.demand_peak > 1.15 * ctx.demand_now
        if peak_ahead and soc < 82 and ctx.queue <= 1:
            return EnergyDecision("charge", 92.0, f"pic prévu dans {60 * ctx.hours_to_peak:.0f} min, je me précharge")
        if ctx.offpeak_price and soc < 80 and ctx.queue == 0:
            return EnergyDecision("charge", 95.0, "électricité en heures creuses")
        if ctx.open_tasks == 0 and soc < 65 and ctx.queue == 0:
            return EnergyDecision("charge", 85.0, "moment calme")
        return EnergyDecision("work")

    def keep_charging(self, soc: float, target: float, ctx: EnergyContext) -> bool:
        """En plein pic, un robot assez chargé quitte la borne si la flotte manque de bras."""
        if soc >= target - 0.1:
            return False
        short = ctx.operational - ctx.charging < self.min_available(ctx)
        return not (short and soc >= 45 and ctx.open_tasks > 0)


class RLPolicy(EnergyPolicy):
    """E3 : politique gloutonne de la Q-table apprise.

    [Cours — phase d'évaluation du TP : epsilon = 0] Aucune exploration ici, on exploite seulement.
    """

    name = "rl"

    def __init__(self, config: EnergyConfig, q_table: np.ndarray | None = None) -> None:
        super().__init__(config)
        from robohive.learning.rl.mdp import ACTIONS, state_index
        from robohive.learning.rl.store import load_q_table

        self.actions, self.state_index = ACTIONS, state_index
        self.q = q_table if q_table is not None else load_q_table(config.q_table)

    def best_action(self, soc: float, ctx: EnergyContext) -> str:
        """Action de plus grande valeur Q dans l'état courant."""
        return self.actions[int(np.argmax(self.q[self.state_index(soc, ctx.demand_now, ctx.demand_peak,
                                                                  ctx.offpeak_price, ctx.queue)]))]

    def decide(self, soc: float, ctx: EnergyContext) -> EnergyDecision:
        if soc <= 12:  # garde-fou de sécurité, commun à toutes les politiques intelligentes
            return EnergyDecision("charge", 60.0, "batterie critique")
        action = self.best_action(soc, ctx)
        if action == "charger":
            return EnergyDecision("charge", 100.0, "ma politique apprise conseille de charger")
        return EnergyDecision("work" if action == "travailler" else "wait", reason="politique apprise")

    def keep_charging(self, soc: float, target: float, ctx: EnergyContext) -> bool:
        return soc < 99.5 and (soc < 25 or self.best_action(soc, ctx) == "charger")


def make_energy_policy(config: EnergyConfig) -> EnergyPolicy:
    """Fabrique : nom de configuration -> politique."""
    policies = {p.name: p for p in (ThresholdPolicy, OpportunisticPolicy, PredictivePolicy, RLPolicy)}
    return policies[config.policy](config)
