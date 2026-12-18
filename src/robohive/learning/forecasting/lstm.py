"""Prévision par réseau récurrent LSTM (F8, Deep Learning).

Un LSTM lit une séquence et conserve une **mémoire** ; ses portes apprennent ce qu'il faut retenir ou
oublier. Ici la séquence est celle des 28 derniers jours, un vecteur de 30 créneaux par jour. L'état final,
complété par le calendrier du jour à prévoir, donne d'un coup les 30 créneaux du lendemain.

Petit modèle volontairement : moins de deux ans de données, entraînement sur processeur en quelques secondes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch import nn

WINDOW = 28


class DemandLSTM(nn.Module):
    """LSTM à une couche suivi d'une tête linéaire."""

    def __init__(self, n_slots: int, n_calendar: int, hidden: int = 48) -> None:
        super().__init__()
        self.lstm = nn.LSTM(n_slots + n_calendar, hidden, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(0.2), nn.Linear(hidden + n_calendar, 64), nn.ReLU(),
                                  nn.Linear(64, n_slots), nn.Softplus())  # Softplus : sortie toujours positive

    def forward(self, past: torch.Tensor, calendar: torch.Tensor) -> torch.Tensor:
        """`past` : (lot, jours, créneaux + calendrier) ; `calendar` : calendrier du jour à prévoir."""
        _, (state, _) = self.lstm(past)
        return self.head(torch.cat([state[-1], calendar], dim=1))


def day_calendar(matrix: pd.DataFrame, holiday: np.ndarray) -> np.ndarray:
    """Calendrier d'un jour : jour de la semaine (indicatrices), mois sur un cercle, jour férié."""
    days = matrix.index
    weekday = np.eye(7)[days.day_of_week]
    angle = 2 * np.pi * (days.day_of_year.to_numpy() / 365.25)
    return np.column_stack([weekday, np.sin(angle), np.cos(angle), holiday]).astype(np.float32)


def train_lstm(matrix: pd.DataFrame, holiday: np.ndarray, train_end: int, valid_end: int, seed: int = 1,
               epochs: int = 150) -> tuple[np.ndarray, int]:
    """Entraîne puis prédit tous les jours. Renvoie (prévisions par jour, nombre d'époques retenu).

    Les indices de jours respectent l'ordre du temps : entraînement < `train_end` <= validation < `valid_end`.
    Le réseau ne voit que les jours **antérieurs** au jour prévu.
    """
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    calendar = day_calendar(matrix, holiday)
    scale = float(matrix.iloc[:train_end].to_numpy().mean()) or 1.0
    values = (matrix.to_numpy() / scale).astype(np.float32)
    inputs = np.concatenate([values, calendar], axis=1)
    past = torch.tensor(np.stack([inputs[d - WINDOW:d] for d in range(WINDOW, len(values))]))
    target, today = torch.tensor(values[WINDOW:]), torch.tensor(calendar[WINDOW:])
    fit, check = slice(0, train_end - WINDOW), slice(train_end - WINDOW, valid_end - WINDOW)

    model = DemandLSTM(values.shape[1], calendar.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss = nn.PoissonNLLLoss(log_input=False)
    best, best_state, best_epoch = float("inf"), model.state_dict(), 0
    for epoch in range(1, epochs + 1):
        model.train()
        for batch in torch.randperm(fit.stop).split(32):
            optimizer.zero_grad()
            loss(model(past[batch], today[batch]), target[batch]).backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            score = float(loss(model(past[check], today[check]), target[check]))
        if score < best - 1e-4:
            best, best_epoch = score, epoch
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        elif epoch - best_epoch > 25:
            break
    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        predictions = model(past, today).numpy() * scale
    return np.vstack([np.full((WINDOW, values.shape[1]), np.nan), predictions]), best_epoch
