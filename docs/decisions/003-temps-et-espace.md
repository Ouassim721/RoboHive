# ADR 003 — Échelle : un pas = 10 s, une case = 5 m
**Contexte.** Il faut simuler une journée (16 h) en quelques secondes pour les campagnes, tout en montrant chaque robot.
**Décision.** Un pas vaut 10 s et une case 5 m, soit 0,5 m/s à vide ; un robot chargé avance un pas sur deux. Une journée fait 5 760 pas.
**Conséquences.** Environ 1 ms par pas pour 12 robots. Les accélérations et les arrêts inférieurs à 10 s ne sont pas représentés.
