# Fiches des modèles

Tous sont petits, entraînés sur processeur et régénérables par `make train` (environ 8 minutes).

| Fichier | Modèle | Données | Mesure sur données jamais vues | Limite |
| --- | --- | --- | --- | --- |
| `forecast_gbm.txt` | LightGBM, commandes par demi-heure | Historique simulé de deux ans, de forme calée sur Online Retail II | WAPE 0,19 contre 0,47 pour « comme la semaine dernière » | Pas de prévision par catégorie |
| `vision_cnn.pt` | CNN, 220 000 paramètres | Fashion-MNIST (MIT), 55 000 images | 91,9 % d'exactitude | Images propres de 28 × 28 pixels |
| `vision_samples.npz` | Réponses du CNN sur 1 000 images de test | Fashion-MNIST | Rejouées par la simulation | |
| `q_dp.npy` | Solution exacte du MDP de recharge | Modèle décrit dans `configs/learning.yaml` | Optimale pour ce modèle | Modèle simplifié |
| `q_learning.npy` | Q-Learning | 5 000 journées simulées | 94 % des actions de la solution exacte, sur le même MDP | |
| `q_federated.npy` | Q-tables agrégées | Entrepôt complet, 48 journées | Voir figure `d4_entrepot` | |
| `dqn.npz` | DQN, deux couches de 64 | Environnement de recharge | Récompense proche du Q-Learning | Comparaison seulement |
| `association_rules.json` | 3 294 règles FP-Growth | Online Retail II, 28 473 paniers | Lift médian 2,46 | Gain faible en simulation |
