---
title: "Sprint 8 — Résilience"
subtitle: "Black Friday, pannes et réseau dégradé"
date: 2026-12-18
output: sprint-08_resilience
---
# 1. Résumé exécutif
Dans cinq situations dégradées, RoboHive garde entre 92 et 95 % de commandes à temps, sauf sous le Black Friday où il tombe à 52 %. La référence naïve reste entre 8 et 39 %.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Pannes de robot, de borne, d'allée, du serveur | Atteint |
| Réallocation, technicien | Atteint |
| Tableau de robustesse | Atteint |

# 3. Ce qui a été construit
![Un robot en panne, sa mission réattribuée](../../docs/images/breakdown.png)

Chaque panne peut être déclenchée en direct depuis l'onglet Réglages.

# 4. Décisions de conception
Un robot en panne devient un obstacle : les autres replanifient, ses missions repartent aux enchères, un technicien se déplace.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Défis de l'IAD : pannes | `core/scenario.py` |
| Engagement rompu | `core/engine.py` : `release_task` |
| Réseau imparfait | `communication/network.py` |

# 6. Résultats
Huit journées par situation et par système. La référence combine premier arrivé, premier servi, chemins réactifs et recharge à 20 %.

![Commandes parties à temps](../../experiments/results/figures/d7_resilience.png)

| Commandes emballées | Référence | RoboHive |
| --- | --- | --- |
| Black Friday | 223 | 468 |
| Pannes de robots | 78 | 137 |
| Allées bloquées | 83 | 135 |
| 30 % de messages perdus | 95 | 165 |
| Serveur coupé deux heures | 88 | 203 |

Sous le Black Friday, douze robots ne suffisent pas pour une demande multipliée par cinq : près de la moitié des commandes sont en retard. Aucune collision, aucun robot à plat.

# 7. Problèmes rencontrés et solutions
Les pannes ont révélé le blocage entre technicien et robots décrit au Sprint 3.

# 8. Pour comprendre le code
1. `core/scenario.py` — déclencher un événement.
2. `agents/robot.py` : `break_down`, `repair`.
3. `agents/humans/technician.py`.

# 9. Questions probables de l'enseignant
- **La référence est-elle volontairement faible ?** Elle combine trois règles simples et courantes. Les rapports 3 à 5 isolent l'effet de chacune.

# 10. Suite
Sprint 9 : dimensionner la flotte et mesurer l'impact sur l'emploi.
