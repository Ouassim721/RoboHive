# ADR 008 — Une personne peut longer un robot à l'arrêt

**Statut** : accepté (Sprint 3)

## Contexte
Une allée fait une case de large. La première règle interdisait à toute personne d'entrer sur la case d'un robot.
Les robots, eux, s'arrêtent à l'approche d'une personne. Quand un robot tombait en panne dans une allée pleine, les
robots attendaient la réparation et le technicien attendait qu'ils partent : blocage définitif. Mesuré sur la campagne
`communication` : certaines graines tombaient à 56 ou 71 commandes emballées au lieu d'environ 130.

## Décision
- Une personne peut passer à côté d'un robot **à l'arrêt** (une case mesure 5 m), jamais d'un robot en mouvement.
- Tant qu'une personne longe un robot, celui-ci ne démarre sous aucun prétexte, même pour s'éloigner.

## Conséquences
- La garantie de sécurité est inchangée, et même renforcée : aucun robot ne roule vers une personne. Elle est testée
  à chaque pas dans `tests/test_safety.py`.
- `test_technician_gets_through_a_queue_of_robots` rejoue les deux cas qui bloquaient.
