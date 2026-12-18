"""Tarif de l'électricité heures pleines / heures creuses (F7).

Les prix sont des **hypothèses de simulation** paramétrables (`energy.price_peak`, `energy.price_offpeak`).
"""

from __future__ import annotations

from robohive.core.config import EnergyConfig


def is_offpeak(hour: float, config: EnergyConfig) -> bool:
    """Vrai en heures creuses. La plage peut franchir minuit (22 h -> 7 h)."""
    start, end = config.offpeak_hours
    h = hour % 24
    return (start <= h < end) if start <= end else (h >= start or h < end)


def price(hour: float, config: EnergyConfig) -> float:
    """Prix du kWh (en euros) à l'heure donnée."""
    return config.price_offpeak if is_offpeak(hour, config) else config.price_peak
