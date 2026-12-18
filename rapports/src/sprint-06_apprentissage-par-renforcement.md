---
title: "Sprint 6 — Apprentissage par renforcement"
subtitle: "Calculer, puis apprendre, quand se recharger"
date: 2026-12-18
output: sprint-06_apprentissage-par-renforcement
---
# 1. Résumé exécutif
La recharge est formulée comme un MDP de 240 états. La programmation dynamique le résout exactement ; le Q-Learning retrouve 94 % des mêmes actions sans connaître le modèle. Dans l'entrepôt, la politique apprise envoie 79 % des commandes à temps, contre 62 % pour la règle à 20 % et 82 % pour notre règle prédictive.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| MDP documenté, Value et Policy Iteration, carte de politique | Atteint |
| Q-Learning, comparaison avec la solution exacte | Atteint |
| DQN, apprentissage fédéré | Atteint |

# 3. Ce qui a été construit
Le MDP est expliqué dans `docs/mdp_recharge.md` : états, actions, transitions, récompenses, propriété de Markov, rôle de γ.

# 4. Décisions de conception
ADR 010 : on apprend d'abord dans un environnement rapide, puis on affine dans l'entrepôt complet. La règle prédictive reste la politique par défaut, car elle fait légèrement mieux et s'explique en une phrase.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Équation de Bellman | `dynamic_programming.py` : `action_values` |
| Value et Policy Iteration | `value_iteration`, `policy_iteration` |
| Q-Learning, ε-greedy | `q_learning.py` : `learn`, `epsilon_at` |
| Parameter Server, Ray Actors | `federated/parameter_server.py` |

# 6. Résultats
![Politiques selon γ](../../experiments/results/figures/d4_politiques.png)

Plus γ est grand, plus le robot anticipe : avec γ = 0,97, il charge jusqu'à 40 % si un pic est annoncé, mais seulement sous 10 % pendant le pic.

![Apprentissage](../../experiments/results/figures/d4_apprentissage.png)

![Seul ou ensemble](../../experiments/results/figures/d4_federe.png)

À expérience égale, partager les tables accélère nettement l'apprentissage. Le DQN progresse en beaucoup moins de journées que le Q-Learning, au prix d'un modèle illisible.

![Dans l'entrepôt complet](../../experiments/results/figures/d4_entrepot.png)

L'affinage dans l'entrepôt ne montre pas de progression nette d'un tour à l'autre : la table de départ était déjà bonne, et six tours sont peu.

# 7. Problèmes rencontrés et solutions
Avec α = 0,1 constant et γ élevé, la table ne se stabilisait pas. α décroît maintenant avec le nombre de visites.

# 8. Pour comprendre le code
1. `rl/mdp.py` : `build_mdp`.
2. `rl/dynamic_programming.py` : `value_iteration`.
3. `rl/q_learning.py` : `QLearner.learn` — une ligne, celle du cours.
4. `federated/parameter_server.py` : `federated_average`.

# 9. Questions probables de l'enseignant
- **Q-Learning et programmation dynamique doivent-ils converger vers la même politique ?** Oui sur le même MDP, si tous les états sont visités et que α décroît. Non dans l'entrepôt, qui n'est pas exactement le MDP.
- **Pourquoi ne pas utiliser la politique apprise par défaut ?** Elle ne fait pas mieux que la règle prédictive : 79 % contre 82 %, écart faible devant la dispersion.

# 10. Suite
Sprint 7 : les humains, les trois modes et la vision.
