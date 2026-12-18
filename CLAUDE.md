# Règles permanentes du projet RoboHive (pour Claude Code)

La source de vérité est `CAHIER_DES_CHARGES_ROBOHIVE.md`. À la reprise : lire ce fichier, puis `PROGRESS.md`,
puis continuer exactement là où le travail s'est arrêté, **sans reposer** les questions déjà répondues.

## Mode autonome (§14)
- Aucune validation demandée entre les sprints : décider, écrire un ADR dans `docs/decisions/`, continuer.
- Blocage : plan B du §16, sinon contournement documenté et ajouté au bilan final.
- Fin de sprint : tests + rapport PDF daté (`tools/make_report.py`) + tag git + `PROGRESS.md`.
- Rien n'est « terminé » sans avoir été exécuté réellement (tests, scénarios, API, interface).
- Ne jamais inventer un résultat : tout chiffre vient d'une exécution, tout chiffre « réel » a une source,
  sinon il est marqué « hypothèse de simulation ».

## Standards de code (§13)
- Noms en anglais ; commentaires, docstrings et documentation en français.
- Chaque module commence par une docstring : rôle, notion du cours entre crochets, lien avec le système.
- Chaque classe et fonction a une docstring ; les commentaires expliquent le **pourquoi**.
- Formules écrites au-dessus de leur implémentation. Fonctions courtes, pas d'abstraction inutile.
- Aucune constante magique : les paramètres vivent dans `configs/`.
- Typage partout, `ruff` sans erreur, `pytest` au vert avant chaque fin de sprint.

## Git
- Travail sur `dev`, commits atomiques en français (`feat:`, `fix:`, `docs:`...), un tag par sprint.
- **Aucun `push`**, aucune réécriture d'historique. Fusion dans `main` seulement à la clôture, tests au vert.

## Commandes
- `make` n'est pas installé sur la machine : `.\make.cmd <cible>` (Windows) ou `make <cible>` (Linux/macOS).
  Les deux appellent `tools/tasks.py`, seule définition des tâches.
- Python du projet : `.venv\Scripts\python.exe` (3.11).

## Priorités
1. Observabilité : toute fonctionnalité a une traduction visuelle (§10).
2. MoSCoW : jamais un COULD avant que tous les MUST soient finis.
