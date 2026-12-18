"""A5 — Dispatcher humain simulé, et mode manuel « Défiez l'IA ».

[Cours SMA — rationalité limitée] Le dispatcher voit une partie des tâches, estime les distances à l'œil,
met du temps à décider et se fatigue. Ces limites sont des **hypothèses de simulation** paramétrables
(`humans.visible_tasks`, `humans.decision_ticks`).
"""

from __future__ import annotations

from robohive.allocation.base import Allocator, RobotBelief
from robohive.orders.orders import Task


class HumanDispatcherAllocator(Allocator):
    """Affectation par une personne : une décision à la fois, avec une perception bruitée."""

    name = "human_dispatcher"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.ready_at = 0.0

    def assign(self, tasks: list[Task], robots: list[RobotBelief]) -> list[tuple[Task, str]]:
        """Une seule affectation, lorsque le temps de réflexion est écoulé."""
        engine, cfg = self.engine, self.engine.config.humans
        if engine.tick < self.ready_at:
            return []
        fatigue = engine.dispatcher_fatigue()
        self.ready_at = engine.tick + cfg.decision_ticks * (1 + fatigue)
        visible = sorted(tasks, key=lambda t: t.id)[:cfg.visible_tasks]
        task = max(visible, key=lambda t: t.priority)
        noise = 0.35 + 0.4 * fatigue

        def perceived(robot: RobotBelief) -> float:
            """Distance estimée à l'œil : juste en moyenne, mais imprécise."""
            return self.distance(robot, task) * engine.rng.normal(1.0, noise)

        return [(task, min(robots, key=perceived).name)]


class ManualAllocator(Allocator):
    """Aucune décision automatique : un vrai humain affecte les tâches dans l'interface (F17)."""

    name = "manual"
    allows_queue = True  # la personne peut donner une mission d'avance à un robot occupé
