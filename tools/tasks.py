"""Lanceur de tâches du projet (appelé par `Makefile` et `make.cmd`).

Une seule définition des commandes pour Windows et Linux : `make` n'est pas installé partout,
Python l'est toujours puisque le projet en dépend.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
NPM = shutil.which("npm") or "npm"


def sh(*cmd: str, cwd: Path = ROOT) -> None:
    """Exécute une commande et s'arrête à la première erreur."""
    print("$", " ".join(cmd), flush=True)
    code = subprocess.run(cmd, cwd=cwd).returncode
    if code:
        sys.exit(code)


def setup() -> None:
    """Installe les dépendances Python et celles de l'interface, puis construit l'interface."""
    sh(PY, "-m", "pip", "install", "-q", "uv")
    sh(PY, "-m", "uv", "pip", "install", "--python", PY, "-e", ".[dev]")
    frontend()


def frontend() -> None:
    """Construit l'interface web (frontend/dist), servie ensuite par l'API."""
    sh(NPM, "install", "--no-fund", "--no-audit", cwd=ROOT / "frontend")
    sh(NPM, "run", "build", cwd=ROOT / "frontend")


def data() -> None:
    """Télécharge les jeux publics et en tire la calibration."""
    sh(PY, "tools/download_data.py")
    sh(PY, "-m", "robohive.orders.calibration")


def train() -> None:
    """Réentraîne tous les modèles : prévision, RL, vision, règles d'association."""
    for module in ("forecasting.train", "rl.train", "federated.train", "vision.train", "slotting.train"):
        sh(PY, "-m", f"robohive.learning.{module}")


def test() -> None:
    """Lance tous les tests, répartis sur plusieurs processus."""
    sh(PY, "-m", "pytest", "-n", "6")


def lint() -> None:
    """Vérifie le style du code."""
    sh(PY, "-m", "ruff", "check", "src", "tests", "tools")


def run() -> None:
    """Simule une journée type sans interface et affiche les KPI."""
    sh(PY, "-m", "robohive.cli", "run", "journee_type")


def demo() -> None:
    """Lance l'API et ouvre l'interface dans le navigateur."""
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        frontend()
    sh(PY, "-m", "robohive.api.server")


def experiments() -> None:
    """Relance toutes les campagnes puis régénère toutes les figures."""
    sh(PY, "-m", "robohive.experiments.campaigns", "all")
    sh(PY, "-m", "robohive.experiments.fleet_sizing_tune")
    sh(PY, "-m", "robohive.experiments.benchmark")
    sh(PY, "-m", "robohive.experiments.plots")


def notebooks() -> None:
    """Régénère et exécute les notebooks."""
    sh(PY, "tools/make_notebooks.py")


def capture() -> None:
    """Refait les captures d'écran de l'interface (Chrome requis)."""
    sh(PY, "tools/capture.py")


def report() -> None:
    """Régénère tous les rapports PDF depuis rapports/src."""
    sh(PY, "tools/make_report.py", "--all")


def spade() -> None:
    """Démarre le serveur XMPP (Docker) puis une démonstration avec de vrais agents SPADE."""
    sh("docker", "compose", "-f", "docker/docker-compose.yml", "up", "-d", "xmpp")
    sh(PY, "-m", "robohive.cli", "spade-demo")


def clean() -> None:
    """Supprime uniquement les caches régénérables du projet."""
    for name in (".pytest_cache", ".ruff_cache"):
        shutil.rmtree(ROOT / name, ignore_errors=True)


TARGETS = {f.__name__: f for f in (setup, data, train, test, lint, run, demo, experiments, report,
                                   frontend, notebooks, capture, spade, clean)}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or sys.argv[1] not in TARGETS:
        print("Cibles disponibles :")
        for name, func in TARGETS.items():
            print(f"  {name:12s} {(func.__doc__ or '').strip()}")
        sys.exit(0 if len(sys.argv) == 1 else 2)
    TARGETS[sys.argv[1]]()
