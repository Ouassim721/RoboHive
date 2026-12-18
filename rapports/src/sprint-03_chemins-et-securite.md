---
title: "Sprint 3 — Chemins coopératifs et sécurité"
subtitle: "Des robots qui ne se percutent pas, ne se bloquent plus et respectent les personnes"
date: 2026-12-18
output: sprint-03_chemins-et-securite
---
# 1. Résumé exécutif
Les robots réservent leurs cases à l'avance. Sur une journée type, les interblocages passent de 190 à 0 et les quasi-collisions de 537 à 7. Dans le piège à robots, trois fois plus de commandes sont emballées. Un robot s'arrête toujours devant une personne.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| P1 réservations, P2 négociation, détection d'interblocages | Atteint |
| Halo de sécurité autour des personnes | Atteint |
| Scénario `interblocage` | Atteint |

# 3. Ce qui a été construit
![Le piège à robots : un couloir d'une case entre deux zones](../../docs/images/trap.png)

`planning/cooperative_astar.py` cherche un chemin dans l'espace **et** le temps ; `reservation_table.py` est le tableau partagé ; `conflict_negotiation.py` fait céder le passage ; `safety_layer.py` a toujours le dernier mot.

![Négociation d'un passage : R02 demande, R03 cède](../../docs/images/negotiation.png)

# 4. Décisions de conception
- ADR 004 : la collision est impossible par construction, quelle que soit la stratégie. Les stratégies se comparent donc sur les interblocages et les quasi-collisions.
- ADR 008 : une personne peut longer un robot à l'arrêt, jamais un robot en mouvement.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Agent réactif | `safety_layer.py` : `filter_humans` |
| Interaction indirecte (tableau noir) | `reservation_table.py` : `reserve` |
| Négociation | `conflict_negotiation.py` : `propose_yield`, `answer_yield` |
| Émergence | Les bouchons du mode réactif, que personne n'a programmés |

# 6. Résultats
Huit journées par variante ; trait fin : écart-type.

![Journée type](../../experiments/results/figures/d2_planification.png)

![Piège à robots](../../experiments/results/figures/d2_piege.png)

Aucune collision dans aucune variante. Dans le piège, il reste en moyenne 1,25 interblocage avec les réservations : ils sont détectés puis résolus, pas supprimés. La négociation seule (P2) supprime presque tous les interblocages en entrepôt normal, mais reste variable dans le piège.

# 7. Problèmes rencontrés et solutions
- **Flotte figée** : le technicien attendait que les robots libèrent l'allée, et eux attendaient la réparation. Trouvé en regardant les graines les plus mauvaises au lieu de la moyenne. Voir ADR 008.

# 8. Pour comprendre le code
1. `planning/astar.py` : `astar` — la version simple, sans le temps.
2. `planning/cooperative_astar.py` : `cooperative_path` — la même avec l'instant.
3. `planning/traffic.py` : `_plan_cooperatively` — qui planifie en premier.
4. `planning/deadlock.py` : `find_cycles` — « A attend B qui attend A ».
5. `safety/safety_layer.py` : `filter_humans`, `arbitrate`.

# 9. Questions probables de l'enseignant
- **Est-ce optimal ?** Non. Les robots planifient l'un après l'autre par priorité. CBS donnerait l'optimum mais son coût explose avec le nombre de robots.
- **Comment prouvez-vous l'absence de collision ?** Par construction (une case n'est accordée qu'à un robot) et par des tests qui vérifient chaque pas de chaque scénario.

# 10. Suite
Sprint 4 : négociation des missions et pannes de communication.
