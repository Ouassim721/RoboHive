"""Figures des rapports, tirées uniquement des fichiers de `experiments/results/`.

Conventions : barres = moyenne sur les graines, trait fin = écart-type ; bleu = solution retenue, gris = points
de comparaison ; une seule échelle par graphique. Une campagne absente est simplement ignorée.

Usage : python -m robohive.experiments.plots
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes

from robohive.experiments.campaigns import RESULTS

FIGURES = RESULTS / "figures"
BLUE, GREY, INK, MUTED, GRID = "#257de0", "#a9b4c2", "#1e293b", "#5b6878", "#e3e8ee"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # ordre fixe, distinguable par les daltoniens
plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": MUTED,
    "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlecolor": INK,
    "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": False, "figure.dpi": 160, "savefig.bbox": "tight", "legend.frameon": False})


def number(value: float, digits: int = 0) -> str:
    """Nombre à la française."""
    return f"{value:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def save(fig: plt.Figure, name: str) -> None:
    """Enregistre une figure."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.png")
    plt.close(fig)
    print("figure :", name)


def load(name: str, suffix: str = "_resume") -> pd.DataFrame | None:
    """Résultats d'une campagne, ou rien si elle n'a pas été lancée."""
    path = RESULTS / f"{name}{suffix}.csv"
    return pd.read_csv(path) if path.exists() else None


def bars(ax: Axes, table: pd.DataFrame, key: str, title: str, best: set[str], scale: float = 1, digits: int = 0,
         labels: bool = True) -> None:
    """Barres horizontales avec valeur au bout et écart-type."""
    names = list(table["variante"])
    mean, spread = table[f"{key}_moy"] * scale, (table[f"{key}_ecart"] * scale).fillna(0)
    y = np.arange(len(names))[::-1]
    ax.barh(y, mean, height=0.62, color=[BLUE if n in best else GREY for n in names])
    ax.errorbar(mean, y, xerr=spread, fmt="none", ecolor=INK, elinewidth=0.9, capsize=2)
    top = float((mean + spread).max()) or 1.0
    for pos, value, dev in zip(y, mean, spread, strict=True):
        ax.text(value + dev + top * 0.02, pos, number(value, digits), va="center", color=INK)
    ax.set(title=title, xlim=(0, top * 1.16), yticks=y)
    ax.set_yticklabels(names if labels else [])
    ax.tick_params(left=False, bottom=False, labelbottom=False)
    ax.spines[["left", "bottom"]].set_visible(False)


def row_of_bars(table: pd.DataFrame, panels: list[tuple[str, str, float, int]], best: set[str], name: str,
                height: float | None = None) -> None:
    """Plusieurs indicateurs côte à côte, mêmes variantes."""
    fig, axes = plt.subplots(1, len(panels), figsize=(10, height or 0.42 * len(table) + 0.7), layout="constrained")
    for i, (ax, (key, title, scale, digits)) in enumerate(zip(axes, panels, strict=True)):
        bars(ax, table, key, title, best, scale, digits, labels=i == 0)
    save(fig, name)


def allocation() -> None:
    """D1 et D8 : stratégies d'allocation, dispatcher humain compris."""
    if (table := load("allocation")) is not None:
        row_of_bars(table, [("taux_a_temps", "Commandes à temps (%)", 100, 0),
                            ("delai_moyen_min", "Délai moyen (min)", 1, 0),
                            ("distance_par_commande_m", "Distance par commande (m)", 1, 0)],
                    {"A3 Contract Net", "A4 enchères groupées"}, "d1_allocation")


def planning() -> None:
    """D2 : circulation, dans l'entrepôt normal et dans le piège à robots."""
    if (table := load("planification")) is None:
        return
    for scenario, name in (("journee_type", "d2_planification"), ("interblocage", "d2_piege")):
        part = table[table["scenario"] == scenario]
        row_of_bars(part, [("interblocages", "Interblocages", 1, 0), ("quasi_collisions", "Quasi-collisions", 1, 0),
                           ("commandes_emballees", "Commandes emballées", 1, 0)], {"P1 réservations"}, name, 2.0)


def hours_axis(ax: Axes, hours: np.ndarray) -> None:
    """Axe des heures de la journée."""
    low, high = int(np.floor(hours.min())), int(np.ceil(hours.max()))
    ticks = np.arange(low, high + 1, 1 if high - low <= 10 else 2)
    ax.set(xlim=(low, high), xticks=ticks)
    ax.set_xticklabels([f"{h % 24} h" for h in ticks])
    ax.grid(axis="y", color=GRID, lw=0.8)


def energy() -> None:
    """D3 : disponibilité de la flotte autour du pic, puis service rendu."""
    table, series = load("energie"), load("energie", "_series")
    if table is None or series is None:
        return
    fig, ax = plt.subplots(figsize=(10, 3.2), layout="constrained")
    mean = series.groupby(["variante", "hour"], sort=False)["available"].mean().unstack(0)
    smooth = mean.rolling(3, center=True, min_periods=1).mean()
    ax.axvspan(13.5, 15, color="#fdecc8", lw=0)
    ax.text(13.55, 12.35, "pic de commandes", color=MUTED)
    for color, name in zip(SERIES, smooth.columns, strict=False):
        ax.plot(smooth.index, smooth[name], color=color, lw=2, label=name)
    hours_axis(ax, smooth.index.to_numpy())
    ax.set(title="Robots disponibles au cours de la journée (sur 12)", ylim=(0, 13))
    ax.legend(ncols=4, loc="lower center", bbox_to_anchor=(0.5, -0.32))
    save(fig, "d3_disponibilite")
    row_of_bars(table, [("taux_a_temps", "Commandes à temps (%)", 100, 0),
                        ("attente_borne_min", "Attente aux bornes (min par robot)", 1, 1),
                        ("cout_energie", "Électricité (€)", 1, 2)], {"E2 prédictive"}, "d3_energie", 2.2)


def communication() -> None:
    """D5 : performance contre nombre de messages, puis effet des pertes."""
    if (table := load("communication")) is None:
        return
    table[["methode", "perte"]] = table["variante"].str.extract(r"(.+), (\d+) %")
    table["perte"] = table["perte"].astype(int)
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.2), layout="constrained")
    for color, (name, part) in zip(SERIES, table.groupby("methode", sort=False), strict=False):
        clean = part[part["perte"] == 0].iloc[0]
        x, y = clean["messages_par_commande_moy"], clean["delai_moyen_min_moy"]
        left.scatter(x, y, s=70, color=color, zorder=3)
        left.annotate(name, (x, y), textcoords="offset points", xytext=(8, 5), color=INK)
        right.errorbar(part["perte"], part["delai_moyen_min_moy"], yerr=part["delai_moyen_min_ecart"], color=color,
                       lw=2, marker="o", ms=6, capsize=2, elinewidth=0.8, label=name)
    left.set(title="Délai moyen (min) selon les messages envoyés", xlabel="messages par commande emballée",
             ylim=(0, 75))
    left.set_xlim(0, left.get_xlim()[1] * 1.25)
    right.set(title="Délai moyen (min) selon les messages perdus", xlabel="messages perdus (%)", xticks=[0, 10, 30],
              ylim=(0, 75))
    right.legend(loc="lower right")
    for ax in (left, right):
        ax.grid(axis="y", color=GRID, lw=0.8)
    save(fig, "d5_messages")


def central_failure() -> None:
    """D5 : travail accompli pendant la coupure du serveur central."""
    if (series := load("panne_centrale", "_series")) is None:
        return
    mean = series.groupby(["variante", "hour"], sort=False)["packed"].mean().unstack(0).cumsum()
    fig, ax = plt.subplots(figsize=(10, 3.0), layout="constrained")
    ax.axvspan(11, 13, color="#fbdcdc", lw=0)
    ax.text(11.05, float(mean.max().max()) * 1.02, "serveur central en panne", color=MUTED)
    for color, name in zip(SERIES, mean.columns, strict=False):
        ax.plot(mean.index, mean[name], color=color, lw=2, label=name)
    hours_axis(ax, mean.index.to_numpy())
    ax.set(title="Commandes emballées depuis 9 h", ylim=(0, float(mean.max().max()) * 1.12))
    ax.legend(loc="lower right")
    save(fig, "d5_panne_centrale")


def main() -> None:
    """Trace tout ce qui peut l'être."""
    for draw in (allocation, planning, energy, communication, central_failure):
        draw()


if __name__ == "__main__":
    main()
