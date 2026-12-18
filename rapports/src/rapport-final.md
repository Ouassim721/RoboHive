---
title: "RoboHive — Rapport final"
subtitle: "Un entrepôt où les robots négocient, anticipent et travaillent avec des personnes"
date: 2026-12-18
output: rapport-final
---
# 1. L'essentiel
RoboHive est un entrepôt simulé dans lequel douze robots autonomes réceptionnent, rangent, préparent et expédient des commandes. Personne ne leur dicte leur travail : ils négocient leurs missions, réservent leurs trajets et se rechargent avant les pics de demande. Tout se voit en direct dans un navigateur.

Sur huit journées simulées, 95 % des commandes partent à temps, contre 47 % avec une règle naïve. Quand le serveur central tombe en panne, 93 % des commandes partent encore à temps, contre 26 % pour un pilotage centralisé.

![Vue générale](../../docs/images/overview.png)

# 2. Le problème
Un entrepôt doit livrer à l'heure, malgré une demande irrégulière, des pannes et des robots qui se gênent. La question du projet : **un groupe d'agents qui négocient peut-il faire aussi bien qu'un cerveau central, tout en résistant mieux aux pannes ?**

# 3. Le système
| Agent | Type | Rôle |
| --- | --- | --- |
| Robot | Hybride : sécurité réactive, décision BDI | Transporter, négocier, se recharger |
| Gestionnaire de commandes | Cognitif | Ouvrir des missions, lancer les appels d'offres |
| Gestionnaire de quais | Cognitif | Camions entrants et sortants |
| Station de recharge | Réactif | Accorder ou refuser une place |
| Superviseur de flotte | Centralisé | Affectation optimale, pour comparaison |
| Personnes | Réactives, avec fatigue | Emballer, réparer, contrôler, superviser |

Un pas de simulation dure dix secondes : événements, décisions, messages, circulation, sécurité, mesures. La couche de sécurité a toujours le dernier mot. Le détail est dans `docs/architecture.md`.

# 4. Protocole de mesure
Huit journées différentes par variante, les mêmes pour toutes. Les figures montrent la moyenne et l'écart-type. Le débit, les durées et les coûts sont des **hypothèses de simulation**, réunies dans `configs/` ; la forme de la demande et les affinités d'achat viennent de ventes réelles (Online Retail II, UCI). Huit graines suffisent pour les grands écarts, pas pour départager deux stratégies proches.

# 5. Résultats

## D1 et D8. Négocier plutôt qu'obéir
![Allocation](../../experiments/results/figures/d1_allocation.png)

Les enchères groupées dépassent toutes les autres stratégies, dispatcher humain simulé compris. Contract Net et affectation optimale centralisée sont équivalents aux incertitudes près.

## D2. Réserver son chemin
![Circulation](../../experiments/results/figures/d2_planification.png)

Aucune collision dans aucune variante : c'est garanti par construction. Les réservations suppriment en plus les interblocages.

## D3. Recharger avant le pic
![Disponibilité](../../experiments/results/figures/d3_disponibilite.png)

![Énergie](../../experiments/results/figures/d3_energie.png)

Avec la recharge à 20 %, presque toute la flotte se retrouve aux bornes en même temps, vers midi. Le retard accumulé se paie au pic. La prévision étale les recharges.

## D4. Apprendre à se recharger
![Politiques](../../experiments/results/figures/d4_politiques.png)

La programmation dynamique et le Q-Learning trouvent des politiques très proches (94 % d'actions identiques). L'anticipation du pic apparaît quand γ augmente. Dans l'entrepôt, la politique apprise (79 % à temps) reste un peu derrière la règle prédictive (82 %).

## D5. Survivre à la panne du serveur
![Panne centrale](../../experiments/results/figures/d5_panne_centrale.png)

Cette robustesse a un prix : deux à cinq fois plus de messages par commande que le pilotage centralisé.

## D6. Humains, robots, ou les deux
![Modes](../../experiments/results/figures/d6_modes.png)

## D7. Quand tout va mal
![Résilience](../../experiments/results/figures/d7_resilience.png)

Le Black Friday reste difficile : une commande sur deux est en retard, car douze robots ne suffisent pas.

# 6. Impact sur l'emploi
![Emplois](../../experiments/results/figures/f19_emplois.png)

À volume égal, 100 postes deviennent 39 en mode hybride et 22 en mode robotisé. La pénibilité moyenne est divisée par deux. La croissance ne compense pas : il faudrait 3,2 fois plus de commandes. Nous proposons donc l'hybride et une transition progressive, détaillée dans `docs/impact_societal.md`.

# 7. Lien avec le cours
| Support | Notions | Où |
| --- | --- | --- |
| SMA | BDI, FIPA-ACL, Contract Net, tableau noir, négociation | `agents/`, `communication/`, `planning/` |
| Architectures | Mesa, SPADE, Ray Tasks, Actors, Tune, Parameter Server | `core/engine.py`, `spade_bus.py`, `experiments/`, `federated/` |
| MDP, PD | Bellman, Value et Policy Iteration | `learning/rl/` |
| TP | Q-Learning, ε-greedy | `learning/rl/q_learning.py` |

Matrice complète : `docs/tracabilite_cours.md`.

# 8. Ce qui n'a pas donné le résultat espéré
- **Le rangement par règles d'association** n'apporte presque rien : 442 m par commande contre 447.
- **Le LSTM** ne bat pas des arbres de décision pour prévoir la demande.
- **L'apprentissage** ne dépasse pas une bonne règle fondée sur la prévision.

# 9. Limites
- Monde en cases de cinq mètres, physique simplifiée, prélèvement robotisé idéalisé.
- Coûts et durées supposés : les écarts relatifs sont plus fiables que les valeurs absolues.
- Le dispatcher humain est un modèle simple, pas une mesure sur de vraies personnes.
- Un seul plan d'entrepôt a servi aux mesures principales.

# 10. Améliorations possibles
1. N'interroger que les robots proches pendant les enchères, pour passer à plusieurs centaines de robots.
2. Comparer la planification par priorité à une méthode optimale (CBS) sur de petits cas.
3. Faire jouer plusieurs personnes à « Défiez l'IA », pour remplacer le dispatcher simulé par des mesures.
