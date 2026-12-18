---
title: "Sprint 10 — Démonstration et finitions"
subtitle: "Huit chapitres, onze minutes, et un plan de secours"
date: 2026-12-18
output: sprint-10_demo-et-finitions
---
# 1. Résumé exécutif
La démonstration est scriptée en huit chapitres qui se lancent d'un clic, avec légendes et pannes programmées. Elle a été exécutée de bout en bout dans un vrai navigateur, sans erreur. Chaque chapitre existe aussi en enregistrement, au cas où.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Narration, écran partagé, Défiez l'IA, replay | Atteint |
| Scénario de soutenance | Atteint |
| Guide, README, notebooks | Atteint |
| Vue 3D, CBS, stigmergie (COULD) | Non réalisés, voir le bilan |

# 3. Ce qui a été construit
![Mode narration](../../docs/images/narration.png)

![Défiez l'IA](../../docs/images/challenge.png)

# 4. Décisions de conception
- Chaque chapitre repart d'une scène neuve et reproductible : on peut en sauter un.
- Dans le chapitre de la réception, la graine est choisie pour que le réseau se trompe : c'est le cas le plus instructif.
- Dans le chapitre de la panne du serveur, seule l'allocation diffère entre les deux côtés.

# 5. Lien avec le cours
`docs/tracabilite_cours.md` relie chaque notion à un fichier et à un endroit de l'interface. Un test vérifie que tout ce qu'il cite existe.

# 6. Résultats
![Anticiper le pic](../../docs/images/peak.png)

# 7. Problèmes rencontrés et solutions
La comparaison « serveur coupé » montrait d'abord la référence naïve, ce qui mélangeait deux effets. Elle oppose maintenant le centralisé optimal au système négocié.

# 8. Pour comprendre le code
1. `configs/demo/soutenance.yaml` — le scénario, modifiable sans programmer.
2. `api/session.py` : `_start_chapter`.
3. `api/replay.py` — les enregistrements.

# 9. Questions probables de l'enseignant
Elles sont réunies, avec les réponses, dans `docs/guide_soutenance.md`.

# 10. Suite
Clôture : rapport final, fusion et bilan.
