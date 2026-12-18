# ADR 011 — Le réseau de neurones demande de l'aide quand il doute

**Statut** : accepté (Sprint 7)

## Décision
- CNN de 220 000 paramètres entraîné sur Fashion-MNIST, sur processeur, en environ deux minutes.
- Sa confiance est **calibrée** (température réglée sur la validation).
- En dessous de **80 %** de confiance, la palette part au contrôle qualité. Sur le test : 85 % des images traitées
  sans intervention avec 2,7 % d'erreurs, contre 8,1 % d'erreurs si l'on acceptait tout.
- La simulation rejoue les réponses du réseau sur 1 000 images de test, au lieu de recalculer : elle reste rapide et
  reproductible, et chaque image montrée est une vraie prédiction.

## Limite
Fashion-MNIST ne contient que des images propres, centrées, en 28 × 28 pixels. Une caméra d'entrepôt serait plus
difficile. Seule la catégorie « mode » passe par le réseau ; les autres produits sont lus par code-barres.
