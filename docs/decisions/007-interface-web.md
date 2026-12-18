# ADR 007 — Interface web : serveur unique, flux WebSocket, plan en PixiJS

**Statut** : accepté (Sprint 2)

## Contexte
L'exigence n°1 est de voir chaque robot travailler (§10), sur un ordinateur portable, pendant une soutenance.

## Décision
- **Un seul processus** : FastAPI exécute la simulation, diffuse l'état et sert la page compilée. Une commande suffit.
- **Deux rythmes d'envoi** : positions et états à chaque pas ; indicateurs, commandes et messages deux fois par seconde.
- **PixiJS** pour le plan (WebGL), **React** pour les panneaux. Le plan interpole entre deux pas : 2 pas par seconde
  suffisent à un mouvement continu.
- **Deux graphiques alignés** (demande prévue, flotte disponible) au lieu d'un graphique à deux échelles, trompeur.
- **Écran partagé** : deux moteurs, même graine, même flux de commandes ; seules les stratégies diffèrent.
- Le serveur n'écoute que sur `127.0.0.1` et refuse les pages d'une autre origine.

## Conséquences
- L'interface ne calcule aucune décision : elle montre l'état du moteur, qui reste testable sans navigateur.
- La page compilée (`frontend/dist`) n'est pas dans git : `make setup` la construit.
