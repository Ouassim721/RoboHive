# ADR 010 — Comment la politique de recharge est apprise, et laquelle est retenue

**Statut** : accepté (Sprint 6)

## Contexte
Le cahier des charges demande la programmation dynamique, le Q-Learning, et si possible DQN et apprentissage fédéré.

## Décision
- Un **environnement intermédiaire** (`learning/rl/environment.py`) reproduit une journée de recharge en quelques
  millisecondes. On y apprend, puis on affine dans l'entrepôt complet (quelques journées, réparties avec Ray).
- γ = 0,97 et α décroissant au lieu des valeurs du TP. Raison et mesures : `docs/mdp_recharge.md`.
- La politique **par défaut reste la règle prédictive E2** : elle a la meilleure part de commandes à temps sur
  `pic_energie` et se justifie en une phrase. Les politiques apprises restent sélectionnables dans l'interface.

## Conséquences
- Les tables apprises sont de petits fichiers versionnés dans `models/`.
- Fédéré contre indépendant : à expérience égale, partager les tables accélère nettement l'apprentissage, sans échanger
  l'historique des robots, seulement leurs tables et leurs nombres de visites.
