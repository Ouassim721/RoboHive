"""Figures des rapports, tirées uniquement des fichiers de `experiments/results/`.

Conventions : barres = moyenne sur les graines, trait fin = écart-type ; bleu = solution retenue, gris = points
de comparaison ; une seule échelle par graphique. Une campagne absente est simplement ignorée.

Usage : python -m robohive.experiments.plots
"""

from __future__ import annotations

import json

import matplotlib
import matplotlib.colors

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


def forecasting() -> None:
    """D3 : erreurs des méthodes de prévision, et une semaine de ventes réelles jamais vue à l'entraînement."""
    detail, report = load("prevision_test", ""), RESULTS / "prevision.json"
    if detail is None or not report.exists():
        return
    real = json.loads(report.read_text(encoding="utf-8"))["ventes_reelles"]["scores"]
    table = pd.DataFrame({"variante": list(real), "MAE_moy": [v["MAE"] for v in real.values()], "MAE_ecart": 0.0})
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 2.9), width_ratios=[1, 1.7], layout="constrained")
    bars(left, table, "MAE", "Erreur moyenne (commandes par demi-heure)", {"Forêt aléatoire", "LightGBM", "LSTM"},
         digits=2)
    detail["date"] = pd.to_datetime(detail["date"])
    week = detail[(detail["date"] >= "2011-11-14") & (detail["date"] < "2011-11-19")].reset_index(drop=True)
    right.plot(week.index, week["orders"], color=GREY, lw=1.6, label="Réel")
    right.plot(week.index, week["LightGBM"], color=BLUE, lw=2, label="Prévu par LightGBM")
    starts = week.index[week["date"] != week["date"].shift()]
    right.set(title="Une semaine de ventes réelles, hors entraînement", xticks=starts + 15, xlim=(0, len(week)),
              ylim=(0, None))
    right.set_xticklabels([f"{d:%d/%m}" for d in week["date"].unique()])
    right.grid(axis="y", color=GRID, lw=0.8)
    right.legend(loc="upper left", ncols=2)
    right.set_ylim(0, right.get_ylim()[1] * 1.15)
    save(fig, "d3_prevision")


def policy_maps() -> None:
    """D4 : politiques lisibles, batterie × demande -> action, selon γ puis selon la méthode."""
    from robohive.learning.rl.mdp import DEMANDS, encode

    path = RESULTS / "rl_politiques.npz"
    if not path.exists():
        return
    tables = np.load(path)
    names = [("gamma_0.5", "Exacte, γ = 0,5"), ("gamma_0.9", "Exacte, γ = 0,9"), ("gamma_0.97", "Exacte, γ = 0,97"),
             ("q_learning", "Q-Learning, γ = 0,97")]
    colors = ["#cfe0f7", "#f47230", "#e3e8ee"]  # travailler, charger, attendre
    fig, axes = plt.subplots(1, 4, figsize=(10, 2.6), sharey=True, layout="constrained")
    for ax, (key, title) in zip(axes, names, strict=True):
        best = tables[key].argmax(axis=1)
        grid = np.array([[best[encode(b, d, 0, 0)] for b in range(10)] for d in range(4)])
        ax.imshow(grid, cmap=matplotlib.colors.ListedColormap(colors), vmin=0, vmax=2, aspect="auto")
        for d in range(4):
            for b in range(10):
                ax.text(b, d, "TCA"[grid[d, b]], ha="center", va="center", fontsize=7.5,
                        color="white" if grid[d, b] == 1 else MUTED)
        ax.set(title=title, xlabel="batterie (%)", xticks=[-0.5, 4.5, 9.5], yticks=range(4))
        ax.set_xticklabels(["0", "50", "100"])
        ax.set_yticklabels(DEMANDS)
        ax.vlines(np.arange(0.5, 9), -0.5, 3.5, color="white", lw=2)
        ax.hlines(np.arange(0.5, 3), -0.5, 9.5, color="white", lw=2)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    fig.supxlabel("T : travailler    C : charger    A : attendre    (heures pleines, aucune file à la borne)",
                  fontsize=9, color=MUTED)
    save(fig, "d4_politiques")


def learning_curves() -> None:
    """D4 : convergence vers la solution exacte, puis apprentissage dans l'environnement réaliste."""
    theory, curves, report = load("rl_convergence", ""), load("rl_courbes", ""), RESULTS / "rl.json"
    if theory is None or curves is None:
        return
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3), layout="constrained")
    mean = theory.groupby("essais")[["part_de_l_optimum", "actions_identiques"]].mean() * 100
    left.axhline(100, color=GREY, lw=1.5, ls="--")
    left.plot(mean.index / 1000, mean["part_de_l_optimum"], color=SERIES[0], lw=2, label="Valeur obtenue")
    left.plot(mean.index / 1000, mean["actions_identiques"], color=SERIES[1], lw=2, label="Actions identiques")
    left.set(title="Q-Learning comparé à la solution exacte (%)", xlabel="milliers d'essais", ylim=(0, 108))
    left.legend(loc="lower right")
    for color, (name, part) in zip(SERIES, curves.groupby("methode", sort=False), strict=False):
        grouped = part.groupby("journee")["recompense"].mean().rolling(60, min_periods=10).mean()
        right.plot(grouped.index, grouped, color=color, lw=2, label=name)
    baseline = json.loads(report.read_text(encoding="utf-8"))["seuil_20"]["recompense"]
    right.axhline(baseline, color=GREY, lw=1.5, ls="--")
    right.text(5000, baseline - 4, "recharge à 20 %", color=MUTED, ha="right", va="top")
    right.set(title="Récompense par journée pendant l'apprentissage", xlabel="journées simulées")
    right.legend(loc="lower right", bbox_to_anchor=(1, 0.12))
    for ax in (left, right):
        ax.grid(axis="y", color=GRID, lw=0.8)
    save(fig, "d4_apprentissage")


def federated() -> None:
    """F15 : apprendre seul ou ensemble."""
    if (table := load("federe", "")) is None:
        return
    fig, ax = plt.subplots(figsize=(6, 2.8), layout="constrained")
    for color, (name, part) in zip(SERIES, table.groupby("mode"), strict=False):
        mean = part.groupby("journees_par_robot")["recompense"].mean()
        ax.plot(mean.index, mean, color=color, lw=2, marker="o", ms=5, label=name.capitalize())
    ax.set(title="Récompense selon l'expérience de chaque robot", xlabel="journées vécues par chaque robot")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.legend(loc="lower right")
    save(fig, "d4_federe")


def learned_in_warehouse() -> None:
    """D4 : les politiques apprises face aux autres, dans l'entrepôt complet."""
    learned, others = load("apprentissage"), load("energie")
    if learned is None or others is None:
        return
    learned = learned[learned["scenario"] == "pic_energie"]
    table = pd.concat([others[~others["variante"].str.startswith("E3")], learned]).reset_index(drop=True)
    row_of_bars(table, [("taux_a_temps", "Commandes à temps (%)", 100, 0),
                        ("delai_moyen_min", "Délai moyen (min)", 1, 0),
                        ("cout_energie", "Électricité (€)", 1, 2)], set(learned["variante"]), "d4_entrepot")


def vision() -> None:
    """F10 : part traitée sans humain et erreurs restantes, selon le seuil de confiance."""
    path = RESULTS / "vision.json"
    if not path.exists():
        return
    report = json.loads(path.read_text(encoding="utf-8"))
    table = pd.DataFrame([{"variante": f"Seuil {float(t):.0%}".replace("%", " %"), "auto_moy": v["automatique"] * 100,
                           "auto_ecart": 0, "err_moy": v["erreur_automatique"] * 100, "err_ecart": 0}
                          for t, v in report["seuils"].items()])
    fig, axes = plt.subplots(1, 2, figsize=(10, 2.5), layout="constrained")
    bars(axes[0], table, "auto", "Palettes rangées sans intervention (%)", {"Seuil 80 %"}, digits=0)
    bars(axes[1], table, "err", "Erreurs parmi elles (%)", {"Seuil 80 %"}, digits=1, labels=False)
    save(fig, "f10_vision")


def slotting() -> None:
    """F9 : effet du rangement."""
    if (table := load("rangement")) is not None:
        row_of_bars(table, [("distance_par_commande_m", "Distance par commande (m)", 1, 0),
                            ("delai_moyen_min", "Délai moyen (min)", 1, 0),
                            ("taux_a_temps", "Commandes à temps (%)", 100, 0)],
                    {str(table.loc[table["distance_par_commande_m_moy"].idxmin(), "variante"])}, "f9_rangement", 2.0)


def modes() -> None:
    """D6 : les trois modes d'exploitation."""
    if (table := load("modes")) is not None:
        row_of_bars(table, [("taux_a_temps", "Commandes à temps (%)", 100, 0),
                            ("marche_par_preparateur_km", "Marche par préparateur (km)", 1, 1),
                            ("cout_par_commande", "Coût par commande (€)", 1, 2)], {"M3 hybride"}, "d6_modes", 2.0)


def resilience() -> None:
    """D7 : référence contre RoboHive dans cinq situations dégradées."""
    if (table := load("resilience")) is None:
        return
    titles = {"black_friday": "Black Friday", "panne_robot": "Pannes de robots", "allee_bloquee": "Allées bloquées",
              "reseau_degrade": "30 % de pertes", "panne_serveur_central": "Serveur coupé"}
    fig, axes = plt.subplots(1, 5, figsize=(10, 1.9), layout="constrained")
    for i, (ax, (scenario, title)) in enumerate(zip(axes, titles.items(), strict=True)):
        bars(ax, table[table["scenario"] == scenario], "taux_a_temps", title, {"RoboHive"}, 100, labels=i == 0)
    fig.suptitle("Commandes parties à temps (%)", x=0.01, ha="left", fontsize=10, color=MUTED)
    save(fig, "d7_resilience")


def fleet_size() -> None:
    """F16 : coût par commande à temps selon la flotte et les places de recharge."""
    if (table := load("dimensionnement", "")) is None:
        return
    grid = table.pivot(index="places", columns="robots", values="cout_par_commande_a_temps")
    fig, ax = plt.subplots(figsize=(7.5, 2.7), layout="constrained")
    ramp = matplotlib.colors.LinearSegmentedColormap.from_list("bleu", ["#eaf2fd", "#257de0", "#0d3c75"])
    # Au-delà de 40 €, la combinaison est mauvaise quoi qu'il arrive : on garde les nuances pour les autres.
    ax.imshow(grid.clip(upper=40), cmap=ramp, aspect="auto")
    best = np.unravel_index(np.argmin(grid.to_numpy()), grid.shape)
    for (i, j), value in np.ndenumerate(grid.to_numpy()):
        ax.text(j, i, number(value, 1), ha="center", va="center", fontweight="bold" if (i, j) == best else "normal",
                color="white" if value > 20 else INK)
    ax.add_patch(plt.Rectangle((best[1] - 0.48, best[0] - 0.46), 0.96, 0.92, fill=False, ec="#f47230", lw=2.5))
    ax.set(title="Coût par commande partie à temps (€), le meilleur encadré", xlabel="robots",
           ylabel="places de recharge", xticks=range(grid.shape[1]), yticks=range(grid.shape[0]))
    ax.set_xticklabels(grid.columns)
    ax.set_yticklabels(grid.index)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    save(fig, "f16_dimensionnement")


def jobs() -> None:
    """F19 : postes par métier selon l'organisation."""
    from robohive.metrics.economics import jobs_report

    if (report := jobs_report()) is None:
        return
    # Ordre fixe des métiers, une couleur chacun ; l'encadrement, constant, est en gris.
    hues = ["#f47230", "#257de0", "#00b894", "#f2a600", "#e24d8b", "#8a78e8", "#12a12b", GREY]
    colors = dict(zip(report["roles"], hues, strict=True))
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    names = [m["nom"] for m in report["modes"]]
    left = np.zeros(len(names))
    for role, title in report["roles"].items():
        values = np.array([m["postes"][role] for m in report["modes"]])
        ax.barh(names, values, left=left, color=colors[role], height=0.62, label=title, edgecolor="white", lw=1.5)
        left += values
    for i, mode in enumerate(report["modes"]):
        text = f"{mode['total']:.0f} postes, pénibilité {number(mode['penibilite'], 1)}/10"
        ax.text(left[i] + 1, i, text, va="center")
    ax.set(title="Postes nécessaires dans un entrepôt de 100 emplois", xlim=(0, max(left) * 1.35))
    ax.invert_yaxis()
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.legend(loc="outside lower center", ncols=4)
    save(fig, "f19_emplois")


def ray_speed() -> None:
    """F20 : durée du même travail selon le nombre de processus."""
    if (table := load("ray_benchmark", "")) is None:
        return
    table["variante"] = ["Séquentiel" if n == 1 else f"Ray, {n} processus" for n in table["processus"]]
    for key in ("duree_s", "demarrage_s"):
        table[f"{key}_moy"], table[f"{key}_ecart"] = table[key], 0
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 2), layout="constrained")
    bars(left, table, "duree_s", "Calcul de 16 simulations (s)", set(table["variante"][1:]), digits=0)
    bars(right, table, "demarrage_s", "Démarrage, une seule fois (s)", set(), digits=0, labels=False)
    save(fig, "f20_ray")


def main() -> None:
    """Trace tout ce qui peut l'être."""
    for draw in (allocation, planning, energy, communication, central_failure, forecasting, policy_maps,
                 learning_curves, federated, learned_in_warehouse, vision, slotting, modes, resilience,
                 fleet_size, jobs, ray_speed):
        draw()


if __name__ == "__main__":
    main()
