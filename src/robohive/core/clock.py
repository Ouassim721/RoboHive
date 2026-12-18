"""Horloge simulée : conversion entre pas de temps (ticks) et heure de l'entrepôt.

[Cours Architectures — Mesa, simulation « pas à pas »] Le temps est discret : à chaque pas, tous les
agents perçoivent, décident puis agissent. Un pas vaut `tick_seconds` secondes simulées.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Clock:
    """Horloge de la simulation.

    Attributs : `start_hour` heure de début, `tick_seconds` durée d'un pas, `tick` pas courant.
    """

    start_hour: float
    tick_seconds: float
    tick: int = 0

    @property
    def hour(self) -> float:
        """Heure courante en décimal, entre 0 et 24 (14,5 = 14 h 30)."""
        return self.hour_at(self.tick)

    def hour_at(self, tick: float) -> float:
        """Heure correspondant à un pas donné."""
        return (self.start_hour + tick * self.tick_seconds / 3600.0) % 24.0

    def ticks(self, minutes: float) -> int:
        """Nombre de pas (au moins 1) correspondant à une durée en minutes."""
        return max(1, round(minutes * 60.0 / self.tick_seconds))

    def tick_of_hour(self, hour: float) -> int:
        """Pas auquel il sera `hour` heures (les heures après minuit s'écrivent 25, 26...)."""
        return round((hour - self.start_hour) * 3600.0 / self.tick_seconds)

    def label(self, tick: float | None = None) -> str:
        """Heure lisible, par exemple « 10:42 »."""
        total = int(round(self.hour_at(self.tick if tick is None else tick) * 3600))
        return f"{total // 3600 % 24:02d}:{total % 3600 // 60:02d}"
