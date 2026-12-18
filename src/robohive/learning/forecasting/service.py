"""Service de prévision de la demande (F8), interrogé par les politiques d'énergie et l'interface.

[Cours Architectures — client-serveur pour l'inférence] Le service détient le modèle entraîné ; les agents
sont des clients qui demandent une prédiction. Si le modèle n'a pas encore été entraîné, il se replie sur
le profil saisonnier moyen (la baseline « naïve saisonnière »).

La prévision de la journée est calculée une fois, puis **corrigée en direct** par le rapport entre les
commandes observées et prévues sur la dernière heure : une hausse imprévue est ainsi prise en compte.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from robohive.core.config import SimConfig
from robohive.learning.forecasting.features import SLOT_MINUTES, day_features
from robohive.learning.forecasting.store import load_gbm
from robohive.orders.generator import OrderGenerator, season_factor

SLOTS = 24 * 60 // SLOT_MINUTES


class ForecastService:
    """Prévision du nombre de commandes par créneau de 30 minutes."""

    def __init__(self, config: SimConfig, generator: OrderGenerator) -> None:
        """`generator` ne sert qu'à connaître l'échelle du site et les promotions annoncées."""
        self.config = config
        self.model_name = "profil saisonnier"
        per_slot = SLOT_MINUTES / 60
        hours = (np.arange(SLOTS) + 0.5) * per_slot
        self.base = np.array([generator.rate(h, include_hidden=False) for h in hours]) * per_slot
        model = load_gbm()
        if model is not None:
            # Le modèle prédit une demande relative au jour moyen ; on la ramène au débit du jour simulé.
            scale = config.orders.rate_per_hour * config.orders.multiplier / season_factor(config.weekday, config.month)
            self.base = np.maximum(0.0, model.predict(day_features(config))) * scale * per_slot
            self.model_name = "LightGBM"
        start, end = config.start_hour, config.start_hour + config.duration_hours
        active = [self.base[int(h / per_slot) % SLOTS] for h in np.arange(start, end, per_slot)]
        self.mean = max(1e-6, float(np.mean(active)))
        self.correction = 1.0
        self._recent: deque[tuple[int, int]] = deque()

    def observe(self, tick: int, arrivals: int, ticks_per_hour: int, hour: float) -> None:
        """Met à jour la correction en direct avec les arrivées réelles de la dernière heure."""
        if arrivals:
            self._recent.append((tick, arrivals))
        while self._recent and self._recent[0][0] < tick - ticks_per_hour:
            self._recent.popleft()
        if tick % 30 == 0 and tick >= ticks_per_hour // 2:
            elapsed = min(1.0, tick / ticks_per_hour)
            expected = np.mean([self._slot_value(hour - d * elapsed) for d in (0.0, 0.5, 1.0)]) * 2 * elapsed
            observed = sum(n for _, n in self._recent)
            # Lissage : quelques commandes de plus ou de moins ne doivent pas affoler la flotte.
            ratio = (observed + 8) / (expected + 8)
            self.correction = float(np.clip(0.7 * self.correction + 0.3 * ratio, 0.5, 2.5))

    def _slot_value(self, hour: float) -> float:
        """Prévision brute du créneau contenant `hour`."""
        return float(self.base[int((hour % 24) * 60 / SLOT_MINUTES) % SLOTS])

    def ratio(self, hour: float) -> float:
        """Demande prévue à une heure, relative à la moyenne de la journée (1 = normale)."""
        return self._slot_value(hour) * self.correction / self.mean

    def peak(self, hour: float, horizon: float) -> tuple[float, float]:
        """Plus forte demande relative dans l'horizon et délai (en heures) avant de l'atteindre."""
        best, delay = self.ratio(hour), 0.0
        for step in np.arange(0.25, horizon + 0.01, 0.25):
            if hour + step >= self.config.start_hour + self.config.duration_hours:
                break
            value = self.ratio(hour + step)
            if value > best + 1e-9:
                best, delay = value, float(step)
        return best, delay

    def staffing(self, block_hours: int = 2) -> list[dict[str, float]]:
        """Équipe à prévoir par tranche horaire : la prévision sert aussi à planifier les humains.

            postes = plafond( commandes par heure au plus fort / (cadence d'une personne × taux d'occupation) )

        Le taux d'occupation visé (75 %) laisse une marge : à 100 %, la moindre variation crée une file d'attente.
        """
        config = self.config
        work, humans = config.work, config.humans
        seconds_per_parcel = (work.pack_human + 0.5) * config.tick_seconds  # une ligne supplémentaire sur deux colis
        pace = {"operateurs": 3600 / seconds_per_parcel, "preparateurs": humans.orders_per_picker_hour}
        rows = []
        for start in np.arange(config.start_hour, config.start_hour + config.duration_hours, block_hours):
            rate = max(self._slot_value(start + h) for h in np.arange(0, block_hours, SLOT_MINUTES / 60))
            rate *= 60 / SLOT_MINUTES
            rows.append({"hour": float(start), "commandes_par_heure": round(rate, 1),
                         **{role: int(np.ceil(rate / (p * humans.target_occupancy))) for role, p in pace.items()}})
        return rows

    def day_curve(self) -> list[float]:
        """Commandes prévues par créneau de 30 min, sur toute la journée (courbe de l'interface)."""
        return [round(float(v), 2) for v in self.base]
