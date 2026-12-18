"""Corps humain simplifié : marche, fatigue, erreurs et pauses (F11).

[Éthique, §11.2] La fatigue simulée sert à **adapter la charge** (pauses, rotation), jamais à sanctionner.

Modèle (hypothèses de simulation, paramètres dans `humans`) :
    fatigue ∈ [0, 1] augmente à chaque pas travaillé et à chaque case marchée, diminue pendant les pauses
    vitesse = vitesse de base × (1 - perte × fatigue), réduite encore avec un chariot chargé
    taux d'erreur = erreur de base + erreur de fatigue × fatigue
"""

from __future__ import annotations

from dataclasses import dataclass

from robohive.core.clock import Clock
from robohive.core.config import HumansConfig


@dataclass
class HumanBody:
    """État physique d'une personne."""

    config: HumansConfig
    next_break: int
    fatigue: float = 0.0
    cells_walked: int = 0
    worked_ticks: int = 0
    break_until: int = -1
    progress: float = 0.0  # fraction de case déjà parcourue

    @classmethod
    def create(cls, config: HumansConfig, clock: Clock, index: int) -> HumanBody:
        """Crée un corps reposé. Les pauses sont décalées pour ne jamais vider tous les postes."""
        period = clock.ticks(config.break_every_hours * 60)
        return cls(config, next_break=int(period * (0.7 + 0.15 * (index % 5))))

    @property
    def speed_factor(self) -> float:
        """Coefficient de vitesse dû à la fatigue (1 = reposé)."""
        return 1.0 - self.config.fatigue_speed_loss * self.fatigue

    @property
    def error_rate(self) -> float:
        """Probabilité d'erreur par ligne préparée."""
        return self.config.error_base + self.config.error_fatigue * self.fatigue

    def on_break(self, tick: int) -> bool:
        """Vrai pendant une pause ; elle repose."""
        if tick < self.break_until:
            self.fatigue = max(0.0, self.fatigue - self.config.fatigue_recovery)
            return True
        return False

    def take_break_if_due(self, tick: int, clock: Clock) -> bool:
        """Commence une pause obligatoire si l'heure est venue."""
        if tick < self.next_break:
            return False
        self.break_until = tick + clock.ticks(self.config.break_minutes)
        self.next_break = self.break_until + clock.ticks(self.config.break_every_hours * 60)
        return True

    def work(self) -> None:
        """Fatigue d'un pas de travail."""
        self.worked_ticks += 1
        self.fatigue = min(1.0, self.fatigue + self.config.fatigue_per_tick)

    def advance(self, loaded: bool = False) -> bool:
        """Fait avancer la marche ; vrai quand une case entière est franchie (plus lent avec un chariot plein)."""
        self.progress += self.config.speed * self.speed_factor * (self.config.cart_slowdown if loaded else 1.0)
        if self.progress < 1.0:
            return False
        self.progress -= 1.0
        return True

    def walked_one_cell(self) -> None:
        """Comptabilise une case marchée."""
        self.cells_walked += 1
        self.fatigue = min(1.0, self.fatigue + self.config.fatigue_per_cell)
