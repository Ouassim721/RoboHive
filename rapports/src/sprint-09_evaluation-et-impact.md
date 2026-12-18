---
title: "Sprint 9 — Évaluation et impact"
subtitle: "Combien de robots, combien d'emplois, et peut-on refaire les mesures ?"
date: 2026-12-18
output: sprint-09_evaluation-et-impact
---
# 1. Résumé exécutif
Onze campagnes produisent toutes les figures. La flotte de douze robots et quatre places de recharge est la moins chère par commande à temps, ou presque. Le modèle d'emplois montre une baisse nette à volume égal, que le mode hybride limite sans l'annuler.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Campagnes Ray, figures D1 à D8 | Atteint |
| Dimensionnement avec Ray Tune | Atteint |
| Emplois, coûts, sensibilité ±50 % | Atteint |

# 3. Ce qui a été construit
![Onglet Résultats](../../docs/images/results.png)

# 4. Décisions de conception
- La grille de dimensionnement est complète (21 combinaisons) : aucune recherche aléatoire nécessaire.
- La croissance du volume n'est pas supposée : c'est la capacité gagnée, mesurée (+26 % en hybride).

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Ray Tasks | `experiments/runner_ray.py` : `run_jobs` |
| Ray Tune | `experiments/fleet_sizing_tune.py` |
| Séquentiel contre parallèle (`test_seq.py`, `test_ray.py`) | `experiments/benchmark.py` |

# 6. Résultats
![Combien de robots ?](../../experiments/results/figures/f16_dimensionnement.png)

Sous dix robots, le coût s'envole car les commandes sont en retard. De dix à seize, il est presque plat (9,1 à 9,6 €) : le choix dépend alors du service voulu, 96 % à temps avec douze robots, 99 % avec seize. Trois journées par combinaison : les écarts de quelques centimes ne sont pas significatifs.

![Emplois](../../experiments/results/figures/f19_emplois.png)

En hybride, il faudrait 3,2 fois plus de commandes pour retrouver les 100 postes de départ. Faire varier chaque hypothèse de ±50 % ne change pas le signe du résultat.

![Le même travail, avec plus de processus](../../experiments/results/figures/f20_ray.png)

Huit processus calculent 3,6 fois plus vite qu'un seul, après une quinzaine de secondes de démarrage. Sur 16 simulations courtes, ce démarrage annule une bonne partie du gain ; sur une campagne de plusieurs centaines, il ne compte plus. Les résultats sont identiques quel que soit le nombre de processus.

# 7. Problèmes rencontrés et solutions
- Une première grille testait six et huit places de recharge alors que le plan en compte quatre : le réglage était plafonné en silence et les colonnes étaient identiques. Une valeur impossible provoque maintenant une erreur, et la grille a été refaite.
- Une première version du modèle d'emplois supposait +40 % de volume, plus que la capacité mesurée. Corrigé.

# 8. Pour comprendre le code
1. `experiments/campaigns.py` : `make_jobs`.
2. `experiments/runner_ray.py` : `run_job`.
3. `metrics/economics.py` : `jobs_by_mode`, `sensitivity`.

# 9. Questions probables de l'enseignant
- **Pourquoi l'accélération n'est-elle pas égale au nombre de processus ?** Le processeur a deux cœurs rapides et huit cœurs lents, et il ralentit quand tous travaillent. Le démarrage de Ray s'ajoute, une seule fois.
- **Vos coûts sont-ils réels ?** Non, ce sont des hypothèses. Les quantités (heures, distances, commandes) sont mesurées.

# 10. Suite
Sprint 10 : la démonstration.
