# ADR 004 — Une couche de sécurité commune à toutes les stratégies
**Contexte.** La stratégie réactive P0 provoquerait des chocs ; or un choc rendrait l'état physique incohérent.
**Décision.** `safety/safety_layer.py` arbitre les déplacements de toutes les stratégies. Les faiblesses de P0 se mesurent en **freinages d'urgence** (`quasi_collisions`), en interblocages et en retards. Un compteur indépendant vérifie les collisions, et un test prouve qu'il sait en détecter.
**Conséquences.** « 0 collision » est vrai pour tous ; la comparaison des chemins porte sur les freinages, les blocages et le débit.
