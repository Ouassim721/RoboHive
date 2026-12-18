---
title: "Sprint 5 — Prévision et énergie prédictive"
subtitle: "Recharger avant le pic, pas pendant"
date: 2026-12-18
output: sprint-05_prevision-et-energie
---
# 1. Résumé exécutif
Un modèle prévoit les commandes par demi-heure ; les robots s'en servent pour se recharger à tour de rôle avant le pic. Sur `pic_energie`, 82 % des commandes partent à temps contre 62 % avec la règle « je recharge à 20 % ». La même prévision propose l'équipe humaine à prévoir.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Références, LightGBM, forêt aléatoire, LSTM | Atteint |
| Validation chronologique | Atteint |
| E1 opportuniste, E2 prédictive, tarifs | Atteint |
| Planification des équipes | Atteint (onglet Courbes) |
| Prévision par catégorie | Reporté : le total par demi-heure suffit aux décisions prises |

# 3. Ce qui a été construit
`learning/forecasting/` entraîne et compare les modèles. `service.py` répond aux robots et se corrige en direct avec les commandes de la dernière heure. `energy/policies.py` contient les politiques.

# 4. Décisions de conception
Deux jeux de données pour deux questions : les **vraies ventes** d'Online Retail II pour comparer honnêtement les méthodes, un **historique simulé** du site pour le modèle utilisé par les robots, car l'entrepôt fictif n'a pas de passé réel.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Proactivité | `energy/policies.py` : `PredictivePolicy.decide` |
| Client-serveur pour l'inférence | `learning/forecasting/service.py` |
| Négociation | `protocols/charging_negotiation.py` |

# 6. Résultats
![Prévision de ventes réelles](../../experiments/results/figures/d3_prevision.png)

La meilleure méthode réduit l'erreur de 22 % par rapport à « comme la semaine dernière ». Les trois modèles appris sont proches ; le LSTM n'apporte rien de plus. Les ventes par demi-heure restent très bruitées (environ 43 % d'erreur relative).

![Robots disponibles pendant la journée](../../experiments/results/figures/d3_disponibilite.png)

![Quatre politiques de recharge](../../experiments/results/figures/d3_energie.png)

Avec le seuil à 20 %, toute la flotte se vide en même temps : à midi il ne reste en moyenne que trois robots sur douze, et le retard accumulé se paie au pic. La prédictive et l'opportuniste ont des résultats voisins ; la première attend sept fois moins aux bornes et consomme moins.

# 7. Problèmes rencontrés et solutions
Le seuil à 20 % consomme *moins* d'électricité : il travaille moins. Le coût doit donc toujours se lire avec le service rendu.

# 8. Pour comprendre le code
1. `forecasting/evaluate.py` : `chronological_split`.
2. `forecasting/service.py` : `observe`, `peak`, `staffing`.
3. `energy/policies.py` : `PredictivePolicy`.

# 9. Questions probables de l'enseignant
- **Pourquoi pas un mélange aléatoire des données ?** Le futur fuiterait dans l'entraînement et les scores seraient trompeurs.
- **Et si la prévision se trompe ?** Elle est corrigée en direct, et un minimum de robots reste toujours disponible.

# 10. Suite
Sprint 6 : laisser les robots apprendre quand se recharger.
