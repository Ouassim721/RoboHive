---
title: "Sprint 7 — Humains, modes et réception intelligente"
subtitle: "Qui fait quoi : personnes, robots, ou les deux"
date: 2026-12-18
output: sprint-07_humains-modes-vision
---
# 1. Résumé exécutif
Trois organisations traitent les mêmes commandes. L'hybride a le meilleur service (92 % à temps) et la plus grande capacité ; le tout-robot est le moins cher ; le manuel impose 6,6 km de marche par préparateur. À la réception, un réseau de neurones reconnaît les vêtements et demande de l'aide quand il doute.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Modes M1, M2, M3 | Atteint |
| Dispatcher humain simulé | Atteint (mesuré au Sprint 4) |
| CNN et contrôle qualité humain | Atteint |
| Rangement ABC et règles d'association | Atteint, effet mesuré faible |

# 3. Ce qui a été construit
![Réception : image, classe prévue, confiance](../../docs/images/reception.png)

# 4. Décisions de conception
ADR 011 : sous 80 % de confiance, la palette part au contrôle qualité. La simulation rejoue de vraies prédictions sur des images de test.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Agents réactifs | `agents/humans/` |
| L'humain dans la boucle | `agents/humans/quality.py` |
| Deep Learning | `learning/vision/cnn.py` |

# 6. Résultats
![Trois modes](../../experiments/results/figures/d6_modes.png)

![Choisir le seuil de confiance](../../experiments/results/figures/f10_vision.png)

Le réseau a raison 91,9 fois sur 100 sur le test. Au seuil de 80 %, il traite seul 85 % des images et se trompe sur 2,7 % d'entre elles.

![Rangement](../../experiments/results/figures/f9_rangement.png)

**Le rangement change peu de choses** : 442 m par commande contre 447 au hasard, un écart inférieur à la dispersion. Les enchères groupées optimisent déjà les tournées, et l'entrepôt est petit. Le calcul théorique, lui, montre bien des articles achetés ensemble plus proches (11,2 cases contre 12,7).

# 7. Problèmes rencontrés et solutions
Un réseau trop sûr de lui n'appellerait jamais à l'aide : sa confiance est recalée sur des images de validation.

# 8. Pour comprendre le code
1. `learning/vision/cnn.py` : `FashionCNN`, `fit_temperature`.
2. `agents/humans/quality.py` : `_decide`.
3. `agents/humans/body.py` — fatigue et pauses.
4. `learning/slotting/association_rules.py` : `mine_rules`.

# 9. Questions probables de l'enseignant
- **Pourquoi garder des humains si le tout-robot coûte moins cher ?** Meilleur service, capacité supérieure, et près de deux fois plus d'emplois. C'est un choix, pas une évidence économique.
- **Fashion-MNIST est-il réaliste ?** Non. Les images sont propres et centrées : c'est un démonstrateur du principe.

# 10. Suite
Sprint 8 : tout casser, et regarder.
