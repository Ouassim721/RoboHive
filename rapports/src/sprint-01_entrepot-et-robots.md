---
title: "Sprint 1 — Entrepôt et robots"
subtitle: "Une journée complète simulée, mesurée et vérifiée"
date: 2026-12-18
output: sprint-01_entrepot-et-robots
---
# 1. Résumé exécutif
Une journée de 16 h (5 760 pas) se simule en 6 à 8 s : camions, commandes calibrées sur de vraies ventes, 12 robots à batterie, emballage et expédition. Le stock est conservé à l'unité près et aucune collision n'est constatée. Avec la configuration de base (FIFO, chemins réactifs, recharge à 20 %), l'entrepôt s'engorge : c'est la situation que les sprints suivants doivent améliorer.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| F1 plan, F2 catalogue et commandes, F3 robots et batterie, F4 camions | Atteint |
| A0/A1 (FIFO, plus proche), P0 (réactif), E0 (seuil) | Atteint |
| KPI exportés | Atteint (`cli run --out`) |

# 3. Ce qui a été construit
Le moteur `core/engine.py` suit toujours le même ordre : messages, événements, commandes, **décisions**, **mouvements**, **actions**, mesures. Les robots raisonnent ainsi tous sur la même image du monde.

# 4. Décisions de conception
ADR 004 (sécurité commune à toutes les stratégies) et ADR 005 (forme de la demande réelle, volume choisi).

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Agent autonome et proactif, BDI | `agents/robot.py:RobotAgent.deliberate` |
| Objet passif | `warehouse/shelves.py:Shelf` |
| Tableau noir | `warehouse/inventory.py:Inventory` |
| Mesa, émergence des embouteillages | `core/engine.py:step`, `planning/traffic.py` |

# 6. Résultats
Scénario `journee_type`, moyenne de 2 graines, configuration de base (P0, E0) :

| Indicateur | FIFO (A0) | Plus proche (A1) |
| --- | --- | --- |
| Commandes reçues | 354,5 | 354,5 |
| Commandes emballées | 192 | 236 |
| Commandes parties à temps | 11,6 % | 15,3 % |
| Interblocages | 171,5 | 206,5 |
| Collisions | 0 | 0 |
| Écart de stock | 0 | 0 |

Ces valeurs ont été remesurées au Sprint 2, après correction d'un défaut : un camion entrant pouvait être mis à quai deux fois et ses palettes comptées en double. Deux graines ne suffisent pas pour conclure finement ; les campagnes du Sprint 9 en utilisent davantage.

# 7. Problèmes rencontrés et solutions
- **Demande trop forte** : elle dépassait la capacité de toutes les stratégies (ADR 005).
- **Robots oisifs dans le plan `interblocage`** : une allée n'était reliée au reste que par une borne, que l'on ne peut pas traverser. Le plan et le contrôle de connexité ont été corrigés ; un test empêche le retour du défaut.
- **Robots coincés devant un poste occupé** : règle « laisser sortir avant d'entrer ».

# 8. Pour comprendre le code
1. `core/engine.py:step` — la boucle.
2. `agents/robot.py:deliberate` — comment un robot choisit son intention.
3. `agents/carrier.py:work` — une tâche est une suite d'étapes.
4. `warehouse/inventory.py:claim` — pourquoi deux robots n'ont jamais la même tâche.

# 9. Questions probables de l'enseignant
- **Quelle différence entre le robot et l'étagère ?** L'étagère ne fait rien si on ne l'appelle pas ; le robot décide seul, par exemple d'aller se recharger.
- **Les données sont-elles réelles ?** La forme de la demande, oui (Online Retail II, UCI). Le volume et les durées des gestes sont des hypothèses de simulation.

# 10. Suite
Sprint 2 : voir les robots travailler dans le navigateur.
