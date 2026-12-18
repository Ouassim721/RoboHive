"""Session de démonstration : une ou deux simulations, leur horloge et les ordres de l'utilisateur.

[Cours Architectures — client-serveur] Le navigateur est un client léger : il envoie des ordres et reçoit
des images. Toute la simulation reste côté serveur, donc plusieurs navigateurs voient la même scène.

- **simple** : un entrepôt ;
- **écran partagé** : à gauche la référence (FIFO, chemins réactifs, recharge à 20 %), à droite RoboHive ;
- **défi** : à gauche l'entrepôt dirigé par une personne, à droite celui du Contract Net.

Les deux simulations partagent la même graine : elles reçoivent exactement les mêmes commandes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from robohive.api.replay import Replay, list_replays
from robohive.api.schemas import (
    ActionCommand,
    AnyCommand,
    AssignCommand,
    ChapterCommand,
    ReplayCommand,
    StartCommand,
    StrategyCommand,
    TimeCommand,
)
from robohive.api.snapshot import fast_state, slow_state, static_state
from robohive.core.config import CONFIGS, ScenarioEvent, deep_merge, load_config, read_yaml
from robohive.core.engine import WarehouseEngine

TICKS_PER_SECOND = 2.0  # vitesse ×1 : deux pas simulés (20 s) par seconde réelle
REFERENCE = {"allocation": {"strategy": "fifo"}, "planning": {"strategy": "reactive"},
             "energy": {"policy": "threshold"}}


@dataclass
class World:
    """Une simulation affichée, avec son titre."""

    title: str
    engine: WarehouseEngine


def load_chapters() -> list[dict[str, Any]]:
    """Chapitres du scénario de soutenance (configs/demo/soutenance.yaml)."""
    return read_yaml(CONFIGS / "demo" / "soutenance.yaml").get("chapters", [])


def chapter_ticks(chapter: dict[str, Any]) -> int:
    """Durée utile d'un chapitre : au moins sa durée annoncée, et toujours un peu après sa dernière légende."""
    marks = [item["after"] for item in chapter.get("captions", []) + chapter.get("actions", [])]
    announced = chapter.get("minutes", 1) * 60 * TICKS_PER_SECOND * chapter.get("speed", 1.0)
    return int(max(announced, max(marks, default=0) + 60))


class Session:
    """État complet de ce qui est montré à l'écran."""

    def __init__(self) -> None:
        self.worlds: list[World] = []
        self.view = "single"
        self.paused = True
        self.speed = 1.0
        self.replay: Replay | None = None
        self.chapter: int | None = None
        self.captions: list[dict[str, Any]] = []
        self.agenda: list[tuple[int, ActionCommand]] = []  # actions programmées par un chapitre
        self.version = 0  # change à chaque nouvelle scène : l'interface recharge alors le plan
        self._budget = 0.0
        self.handle(StartCommand(type="start", scenario="journee_type"))

    # --- Ordres ------------------------------------------------------------------------------------------
    def handle(self, command: AnyCommand) -> None:
        """Exécute un ordre validé. Une erreur compréhensible est levée sous forme de `ValueError`."""
        handlers = {StartCommand: self._start, TimeCommand: self._time, StrategyCommand: self._strategy,
                    ActionCommand: self._action, AssignCommand: self._assign, ReplayCommand: self._replay,
                    ChapterCommand: self._start_chapter}
        handlers[type(command)](command)

    def _start(self, command: StartCommand) -> None:
        """Crée les simulations demandées, puis seulement ferme les anciennes (une erreur ne casse donc rien)."""
        overrides: dict[str, Any] = {"seed": command.seed}
        if command.robots:
            overrides["fleet"] = {"n_robots": command.robots}
        if command.mode:
            overrides["mode"] = command.mode
            if command.mode == "manual":
                overrides["humans"] = {"n_pickers": 12}
        for section, field in (("allocation", "strategy"), ("planning", "strategy"), ("energy", "policy")):
            if value := getattr(command, section):
                overrides[section] = {field: value}
        if command.view == "split" and command.compare_allocation:
            left = deep_merge(overrides, {"allocation": {"strategy": command.compare_allocation}})
            plans = [("Serveur central" if command.compare_allocation == "hungarian" else "Comparaison", left),
                     ("RoboHive", overrides)]
        elif command.view == "split":
            plans = [("Référence : FIFO, chemins réactifs, recharge à 20 %", deep_merge(overrides, REFERENCE)),
                     ("RoboHive", overrides)]
        elif command.view == "challenge":
            manual = deep_merge(overrides, {"allocation": {"strategy": "manual"}})
            robot = deep_merge(overrides, {"allocation": {"strategy": command.allocation or "cnp"}})
            plans = [("Vous", manual), ("L'IA", robot)]
        else:
            plans = [("RoboHive", overrides)]
        worlds = [World(title, WarehouseEngine(load_config(command.scenario, extra))) for title, extra in plans]
        self.close()
        self.worlds, self.view, self.replay = worlds, command.view, None
        self.chapter, self.captions, self.agenda = None, [], []
        if command.skip_to is not None:
            self._skip_to(command.skip_to)
        self._budget = 0.0
        self.version += 1

    def _skip_to(self, hour: float) -> None:
        """Avance sans affichage jusqu'à une heure donnée."""
        for world in self.worlds:
            target = min(world.engine.clock.tick_of_hour(hour), world.engine.end_tick)
            while world.engine.tick < target:
                world.engine.step()

    def _time(self, command: TimeCommand) -> None:
        """Pause, vitesse et pas à pas."""
        if command.speed is not None:
            self.speed = command.speed
        if command.paused is not None:
            self.paused = command.paused
            self._budget = 0.0
        if command.step:
            self.paused = True
            self.advance(command.step)

    def _live(self) -> list[World]:
        """Simulations modifiables ; un replay est un film, on ne peut pas agir dessus."""
        if self.replay:
            raise ValueError("Cette action est impossible pendant un replay")
        return self.worlds

    def _strategy(self, command: StrategyCommand) -> None:
        """Change la stratégie de RoboHive ; la référence (ou la personne) à gauche n'est pas modifiée."""
        engine = self._live()[-1].engine
        for kind in ("allocation", "planning", "energy"):
            if name := getattr(command, kind):
                engine.set_strategy(kind, name)

    def _action(self, command: ActionCommand) -> None:
        """Déclenche un événement dans toutes les simulations affichées, pour rester équitable."""
        done = [self._act(world.engine, command) for world in self._live()]
        if not any(done):
            raise ValueError("Action impossible : cible introuvable, occupée, ou plus de place")

    @staticmethod
    def _act(engine: WarehouseEngine, command: ActionCommand) -> bool:
        """Une action dans une simulation."""
        name = command.action
        if name == "add_robot":
            robot = engine.add_robot()
            if robot:
                engine.log("flotte", f"{robot.name} rejoint la flotte")
            return robot is not None
        if name == "remove_robot":
            target = command.target or next(reversed(engine.robots), "")
            removed = len(engine.robots) > 1 and engine.remove_robot(target)
            if removed:
                engine.log("flotte", f"{target} quitte la flotte")
            return removed
        if name in ("emergency_on", "emergency_off"):
            if not engine.supervisors:
                return False
            engine.supervisors[0].emergency_stop(name == "emergency_on")
            return True
        return engine.scenario.trigger(ScenarioEvent(hour=0, type=name, target=command.target, value=command.value))

    def _assign(self, command: AssignCommand) -> None:
        """Mission confiée à la main, dans l'entrepôt de la personne."""
        if self.view != "challenge":
            raise ValueError("L'affectation manuelle n'existe qu'en mode « Défiez l'IA »")
        if reason := self._live()[0].engine.assign_manually(command.task, command.robot):
            raise ValueError(f"{command.robot} refuse : {reason}")

    def _replay(self, command: ReplayCommand) -> None:
        """Ouvre un enregistrement ou s'y déplace."""
        if command.name:
            if command.name not in list_replays():
                raise ValueError("Enregistrement inconnu")
            replay = Replay.load(command.name)
            self.close()
            self.worlds, self.replay, self.view, self.chapter = [], replay, replay.view, None
            self.captions, self.agenda = replay.captions, []
            self.version += 1
            self.paused = False
        if command.position is not None and self.replay:
            self.replay.seek(command.position)

    def _start_chapter(self, command: ChapterCommand) -> None:
        """Prépare un chapitre de la soutenance : scène, vitesse, légendes et actions programmées."""
        chapters = load_chapters()
        if command.index >= len(chapters):
            raise ValueError("Chapitre inconnu")
        chapter = chapters[command.index]
        self._start(StartCommand.model_validate({"type": "start"} | chapter["start"]))
        self.chapter = command.index
        self.speed, self.paused = chapter.get("speed", 1.0), False
        origin = self.worlds[-1].engine.tick
        self.captions = [{"tick": origin + c["after"], "text": c["text"]} for c in chapter.get("captions", [])]
        self.agenda = [(origin + a["after"], ActionCommand.model_validate(
            {"type": "action"} | {k: v for k, v in a.items() if k != "after"})) for a in chapter.get("actions", [])]

    # --- Temps -------------------------------------------------------------------------------------------
    @property
    def finished(self) -> bool:
        """Vrai quand il n'y a plus rien à jouer."""
        if self.replay:
            return self.replay.finished
        return all(w.engine.finished for w in self.worlds)

    def elapse(self, seconds: float) -> bool:
        """Fait passer du temps réel ; renvoie vrai si la scène a bougé."""
        if self.paused or self.finished:
            return False
        self._budget += seconds * self.speed * TICKS_PER_SECOND
        steps = int(self._budget)
        self._budget -= steps
        if steps:
            self.advance(min(steps, 40))  # machine lente : on ralentit plutôt que d'accumuler du retard
        return steps > 0

    def advance(self, steps: int) -> None:
        """Avance de `steps` pas, en jouant au passage les actions programmées."""
        if self.replay:
            self.replay.advance(steps)
            return
        for _ in range(steps):
            now = self.worlds[-1].engine.tick
            due = [a for t, a in self.agenda if t <= now]
            self.agenda = [(t, a) for t, a in self.agenda if t > now]
            for world in self.worlds:
                for action in due:
                    self._act(world.engine, action)
                if not world.engine.finished:
                    world.engine.step()

    # --- Images ------------------------------------------------------------------------------------------
    def describe(self) -> dict[str, Any]:
        """État des commandes de lecture, joint à chaque image."""
        return {"view": self.view, "paused": self.paused, "speed": self.speed, "version": self.version,
                "chapter": self.chapter, "captions": self.captions, "finished": self.finished,
                "replay": self.replay.describe() if self.replay else None}

    def initial(self) -> dict[str, Any]:
        """Premier message : plans et titres."""
        if self.replay:
            return {"type": "init", "worlds": self.replay.statics, "session": self.describe()}
        worlds = [static_state(w.engine) | {"title": w.title} for w in self.worlds]
        return {"type": "init", "worlds": worlds, "session": self.describe()}

    def frame(self, slow: bool) -> dict[str, Any]:
        """Image courante ; `slow` ajoute les panneaux."""
        if self.replay:
            return {"type": "frame", "worlds": self.replay.worlds(slow), "session": self.describe()}
        worlds = [{"fast": fast_state(w.engine)} | ({"slow": slow_state(w.engine)} if slow else {})
                  for w in self.worlds]
        return {"type": "frame", "worlds": worlds, "session": self.describe()}

    def close(self) -> None:
        """Libère les transports (connexions SPADE éventuelles)."""
        for world in self.worlds:
            world.engine.bus.close()
