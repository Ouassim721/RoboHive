# ADR 005 — Demande : forme réelle, volume choisi
**Décision.** Les ventes réelles UCI *Online Retail II* donnent la forme de la demande (profil horaire, tailles de panier, popularité). Le volume moyen du jour simulé, `orders.rate_per_hour`, est une **hypothèse de simulation** réglée à 23 commandes/h, car l'entrepôt simulé est plus petit que le site réel.
**Pourquoi.** Au premier essai, le facteur jeudi de novembre portait la demande à environ 104 commandes/h, au-delà de la capacité : toutes les stratégies saturaient et la comparaison n'apprenait rien.
**Conséquences.** La flotte est occupée à environ 75 % un jour normal ; les scénarios de pic la mettent sous tension.
