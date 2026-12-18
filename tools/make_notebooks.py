"""Fabrique et exécute les notebooks d'exploration.

Les notebooks restent courts : ils appellent le code du projet au lieu de le recopier. Les générer par script évite
des sorties périmées : chaque cellule est exécutée au moment de l'enregistrement.

Usage : python tools/make_notebooks.py [nom ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

OUT = Path(__file__).resolve().parents[1] / "notebooks"

COMMON = """import json
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from robohive.core.config import ROOT
RESULTS = ROOT / "experiments" / "results"
%matplotlib inline"""

# Suite de cellules : le texte commence par « # », tout le reste est du code.
NOTEBOOKS: dict[str, list[str]] = {
    "1_prevision": [
        "# Prévoir les commandes\nVentes réelles d'Online Retail II (UCI), par demi-heure. Peut-on battre "
        "« comme la semaine dernière » ?",
        COMMON,
        """from robohive.learning.forecasting.history import retail_history
sales = retail_history()
sales.groupby(sales["hour"].astype(int))["orders"].mean().plot.bar(title="Commandes par demi-heure selon l'heure");""",
        "# Comparer honnêtement\nOn apprend sur le passé et on teste sur les mois suivants. "
        "Un mélange au hasard ferait fuiter le futur.",
        """report = json.loads((RESULTS / "prevision.json").read_text(encoding="utf-8"))
pd.DataFrame(report["ventes_reelles"]["scores"]).T.round(3)""",
        "# À retenir\nLes méthodes apprises font mieux que la référence, mais elles sont proches entre elles. "
        "Le LSTM, plus complexe, n'apporte rien de plus ici : c'est un résultat, pas un échec.",
    ],
    "2_recharge": [
        "# Quand un robot doit-il se recharger ?\nUn MDP résolu de deux façons : par le calcul, puis par essais. "
        "Détails dans `docs/mdp_recharge.md`.",
        COMMON,
        """from robohive.learning.rl.mdp import build_mdp, encode, ACTIONS, DEMANDS
from robohive.learning.rl.dynamic_programming import value_iteration, policy_iteration
def carte(policy):
    return pd.DataFrame([[ACTIONS[policy[encode(b, d, 0, 0)]] for b in range(10)] for d in range(4)],
                        index=DEMANDS, columns=[f"{10*b} %" for b in range(10)])
mdp = build_mdp()
exact = value_iteration(mdp)
print("itérations :", exact.iterations, "contre", policy_iteration(mdp).iterations, "pour Policy Iteration")
carte(exact.policy)""",
        "# Effet de γ\nAvec un horizon court, le robot ne se prépare plus au pic.",
        "carte(value_iteration(build_mdp(0.5)).policy)",
        "# Q-Learning : sans connaître P ni R",
        """from robohive.learning.rl.q_learning import QLearner, train_on_mdp, epsilon_at
small = build_mdp(0.9)
learner = QLearner(small.gamma, seed=1)
policy = train_on_mdp(learner, small, 300_000, lambda p: epsilon_at(p, 1.0, 0.2))[-1][1]
print(f"actions identiques à la solution exacte : {(policy == value_iteration(small).policy).mean():.0%}")""",
    ],
    "3_vision": [
        "# Reconnaître un article, et savoir quand on ne sait pas\nCNN entraîné sur Fashion-MNIST "
        "(`robohive.learning.vision.train`).",
        COMMON,
        """data = np.load(ROOT / "models" / "vision_samples.npz")
report = json.loads((RESULTS / "vision.json").read_text(encoding="utf-8"))
names = report["classes"]
print("exactitude sur 10 000 images de test :", report["exactitude_test"])
pd.DataFrame(report["seuils"]).T""",
        "# Les cas où il hésite\nCe sont ceux que la simulation envoie à une personne.",
        """worst = np.argsort(data["confidences"])[:8]
fig, axes = plt.subplots(1, 8, figsize=(14, 2.4))
for ax, i in zip(axes, worst):
    ax.imshow(data["images"][i], cmap="gray"); ax.axis("off")
    ax.set_title(f"{names[data['predictions'][i]]} ?\\nvrai : {names[data['labels'][i]]}", fontsize=8)""",
        """confusion = pd.DataFrame(report["confusion"], index=names, columns=names)
confusion""",
    ],
    "4_resultats": [
        "# Lire les résultats des campagnes\nChaque ligne vient de simulations réelles, avec les mêmes graines "
        "pour toutes les variantes.",
        COMMON,
        """tables = {p.name.removesuffix("_resume.csv"): pd.read_csv(p) for p in sorted(RESULTS.glob("*_resume.csv"))}
columns = ["scenario", "variante", "taux_a_temps_moy", "taux_a_temps_ecart", "delai_moyen_min_moy"]
for name, table in tables.items():
    print("\\n" + name); display(table[columns].round(3))""",
        "# Comparaison appariée\nMême graine, mêmes commandes : on regarde l'écart graine par graine, "
        "plus fiable que deux moyennes.",
        """days = pd.read_csv(RESULTS / "allocation.csv")
days = days.pivot(index="graine", columns="variante", values="taux_a_temps")
days.round(2)""",
    ],
}


def build(name: str) -> None:
    """Assemble, exécute et enregistre un notebook."""
    cells = [nbformat.v4.new_markdown_cell(c) if c.startswith("# ") else nbformat.v4.new_code_cell(c)
             for c in NOTEBOOKS[name]]
    notebook = nbformat.v4.new_notebook(cells=cells)
    notebook.metadata.kernelspec = {"name": "python3", "display_name": "Python 3", "language": "python"}
    NotebookClient(notebook, timeout=300, kernel_name="python3").execute()
    OUT.mkdir(exist_ok=True)
    nbformat.write(notebook, OUT / f"{name}.ipynb")
    print("notebook :", name)


if __name__ == "__main__":
    for wanted in sys.argv[1:] or NOTEBOOKS:
        build(wanted)
