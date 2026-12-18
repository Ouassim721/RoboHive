"""Enregistrement et lecture d'une simulation : la roue de secours de la soutenance (§10.4).

Un enregistrement contient exactement les images envoyées à l'interface. Le rejouer ne demande donc aucun
calcul de simulation, et montre à coup sûr la même chose.

Créer un enregistrement :
    python -m robohive.api.replay journee_type --from-hour 9 --hours 1.5
    python -m robohive.api.replay --chapters        # tous les chapitres de la soutenance
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
from typing import Any

from robohive.core.config import ROOT

REPLAYS = ROOT / "experiments" / "replays"
SLOW_EVERY = 12  # un état complet des panneaux toutes les deux minutes simulées


def list_replays() -> list[str]:
    """Enregistrements disponibles."""
    return sorted(p.name.removesuffix(".json.gz") for p in REPLAYS.glob("*.json.gz"))


class Replay:
    """Lecteur d'un enregistrement."""

    def __init__(self, name: str, data: dict[str, Any]) -> None:
        self.name = name
        self.view: str = data["view"]
        self.statics: list[dict] = data["statics"]
        self.frames: list[list[dict]] = data["frames"]
        self.captions: list[dict] = data.get("captions", [])
        self.index = 0

    @classmethod
    def load(cls, name: str) -> Replay:
        """Lit un enregistrement (le nom doit venir de `list_replays`)."""
        with gzip.open(REPLAYS / f"{name}.json.gz", "rt", encoding="utf-8") as file:
            return cls(name, json.load(file))

    @property
    def finished(self) -> bool:
        """Vrai à la dernière image."""
        return self.index >= len(self.frames) - 1

    def advance(self, steps: int) -> None:
        """Avance de plusieurs images."""
        self.index = min(len(self.frames) - 1, self.index + steps)

    def seek(self, position: float) -> None:
        """Saute à une position entre 0 et 1."""
        self.index = round(position * (len(self.frames) - 1))

    def describe(self) -> dict[str, Any]:
        """Position de lecture."""
        return {"name": self.name, "position": self.index / max(1, len(self.frames) - 1)}

    def worlds(self, slow: bool) -> list[dict[str, Any]]:
        """Image courante, complétée par le dernier état connu des panneaux."""
        frame = self.frames[self.index]
        if not slow:
            return [{"fast": w["fast"]} for w in frame]
        last = next(i for i in range(self.index, -1, -1) if "slow" in self.frames[i][0])
        return [{"fast": w["fast"], "slow": s["slow"]} for w, s in zip(frame, self.frames[last], strict=True)]


def record(session, steps: int, name: str) -> Path:
    """Joue une session sans affichage et enregistre chacune de ses images."""
    statics = session.initial()["worlds"]
    frames = []
    for i in range(steps):
        frames.append(session.frame(slow=i % SLOW_EVERY == 0)["worlds"])
        if session.finished:
            break
        session.advance(1)
    REPLAYS.mkdir(parents=True, exist_ok=True)
    path = REPLAYS / f"{name}.json.gz"
    data = {"view": session.view, "statics": statics, "captions": session.captions, "frames": frames}
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as file:
        json.dump(data, file, separators=(",", ":"))
    return path


def main() -> None:
    """Point d'entrée."""
    from robohive.api.schemas import ChapterCommand, StartCommand
    from robohive.api.session import Session, chapter_ticks, load_chapters

    parser = argparse.ArgumentParser(description="Enregistre une simulation pour la rejouer plus tard")
    parser.add_argument("scenario", nargs="?", default="journee_type")
    parser.add_argument("--from-hour", type=float)
    parser.add_argument("--hours", type=float, default=1.0)
    parser.add_argument("--split", action="store_true", help="référence et RoboHive côte à côte")
    parser.add_argument("--chapters", action="store_true", help="enregistre les chapitres de la soutenance")
    args = parser.parse_args()
    session = Session()
    if args.chapters:
        for i, chapter in enumerate(load_chapters()):
            if chapter.get("record", True):
                session.handle(ChapterCommand(type="chapter", index=i))
                path = record(session, chapter_ticks(chapter), f"chapitre-{i + 1}")
                print(path.name, f"{path.stat().st_size / 1e6:.2f} Mo")
        return
    session.handle(StartCommand(type="start", scenario=args.scenario, skip_to=args.from_hour,
                                view="split" if args.split else "single"))
    path = record(session, round(args.hours * 360), args.scenario)
    print(path.name, f"{path.stat().st_size / 1e6:.2f} Mo")


if __name__ == "__main__":
    main()
