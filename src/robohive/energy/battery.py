"""Modèle de batterie (F3, F7).

Décharge : points de pourcentage retirés à chaque pas, selon l'activité (arrêt, déplacement à vide,
déplacement chargé, manipulation).

Recharge d'une batterie lithium, en deux phases (modèle simplifié du profil « courant constant puis
tension constante ») :
    soc < 80 % : vitesse constante  c_rapide
    soc >= 80 % : vitesse qui décroît linéairement de c_rapide à c_fin quand soc va de 80 à 100 %
Conséquence pratique : passer de 80 à 100 % prend presque aussi longtemps que de 20 à 80 %. C'est ce qui
rend la règle « toujours recharger à 100 % » coûteuse.
"""

from __future__ import annotations

from dataclasses import dataclass

from robohive.core.config import BatteryConfig


@dataclass
class Battery:
    """Batterie d'un robot. `soc` (state of charge) est le niveau en %."""

    config: BatteryConfig
    soc: float
    charged_kwh: float = 0.0

    def drain(self, moved: bool, loaded: bool, working: bool) -> None:
        """Retire la consommation d'un pas."""
        c = self.config
        if moved:
            amount = c.drain_loaded if loaded else c.drain_move
        else:
            amount = c.drain_work if working else c.drain_idle
        self.soc = max(0.0, self.soc - amount)

    def charge_rate(self) -> float:
        """Points de pourcentage gagnés par pas au niveau actuel."""
        c = self.config
        if self.soc < c.knee:
            return c.charge_fast
        progress = (self.soc - c.knee) / (100.0 - c.knee)
        return c.charge_fast + progress * (c.charge_slow_end - c.charge_fast)

    def charge(self) -> float:
        """Recharge pendant un pas. Renvoie l'énergie reçue en kWh."""
        gained = min(100.0 - self.soc, self.charge_rate())
        self.soc += gained
        energy = gained / 100.0 * self.config.capacity_kwh
        self.charged_kwh += energy
        return energy

    def ticks_to(self, target: float) -> int:
        """Nombre de pas pour atteindre `target` % (utile pour annoncer un créneau)."""
        probe, ticks = Battery(self.config, self.soc), 0
        while probe.soc < min(target, 99.9) and ticks < 5000:
            probe.charge()
            ticks += 1
        return ticks

    @property
    def empty(self) -> bool:
        """Robot à plat : immobilisé jusqu'à l'intervention d'un technicien."""
        return self.soc <= 0.0
