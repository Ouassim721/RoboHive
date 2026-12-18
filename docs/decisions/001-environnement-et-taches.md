# ADR 001 — Environnement local et lanceur de tâches
**Contexte.** `make` n'est pas installé sur la machine, et le projet doit se lancer en une commande.
**Décision.** Environnement `.venv` dans le projet. Toutes les tâches sont écrites une fois dans `tools/tasks.py`, appelé par `Makefile` (Linux, macOS) et `make.cmd` (Windows).
**Conséquences.** Aucune installation système. Sous Windows, on tape `.\make.cmd demo` au lieu de `make demo`.
