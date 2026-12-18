"""Ordres acceptés par l'API. Pydantic rejette tout ce qui n'est pas décrit ici."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from robohive.core.config import Allocation, EnergyPolicyName, Mode, Planning


class Command(BaseModel):
    """Base : clés inconnues refusées."""

    model_config = ConfigDict(extra="forbid")


class StartCommand(Command):
    """Lance une nouvelle simulation. `view` choisit une ou deux simulations côte à côte."""

    type: Literal["start"]
    scenario: str
    view: Literal["single", "split", "challenge"] = "single"
    seed: int = Field(1, ge=0, le=10_000)
    robots: int | None = Field(None, ge=1, le=40)
    mode: Mode | None = None
    allocation: Allocation | None = None
    planning: Planning | None = None
    energy: EnergyPolicyName | None = None
    # En écran partagé : à gauche, ne changer que l'allocation au lieu de prendre toute la référence naïve.
    compare_allocation: Allocation | None = None
    skip_to: float | None = Field(None, ge=0, le=48)


class TimeCommand(Command):
    """Pause, vitesse, pas à pas."""

    type: Literal["time"]
    paused: bool | None = None
    speed: float | None = Field(None, ge=0.1, le=50)
    step: int | None = Field(None, ge=1, le=360)


class StrategyCommand(Command):
    """Change une stratégie en direct."""

    type: Literal["strategy"]
    allocation: Allocation | None = None
    planning: Planning | None = None
    energy: EnergyPolicyName | None = None


class ActionCommand(Command):
    """Événement déclenché à la main : panne, blocage, pic..."""

    type: Literal["action"]
    action: Literal["robot_breakdown", "station_down", "station_up", "aisle_blocked", "aisle_cleared",
                    "central_down", "central_up", "network_loss", "truck_arrival", "order_burst",
                    "add_robot", "remove_robot", "emergency_on", "emergency_off"]
    target: str | None = Field(None, max_length=20)
    value: float | None = Field(None, ge=0, le=200)


class AssignCommand(Command):
    """Défiez l'IA : la personne confie une mission à un robot."""

    type: Literal["assign"]
    task: int
    robot: str = Field(max_length=10)


class ReplayCommand(Command):
    """Rejoue un enregistrement, ou se déplace dans celui en cours."""

    type: Literal["replay"]
    name: str | None = Field(None, max_length=80)
    position: float | None = Field(None, ge=0, le=1)


class ChapterCommand(Command):
    """Lance un chapitre du scénario de soutenance."""

    type: Literal["chapter"]
    index: int = Field(ge=0, le=20)


AnyCommand = Annotated[StartCommand | TimeCommand | StrategyCommand | ActionCommand | AssignCommand | ReplayCommand
                       | ChapterCommand, Field(discriminator="type")]


class Envelope(BaseModel):
    """Enveloppe servant à reconnaître le type de l'ordre."""

    command: AnyCommand


def parse_command(data: Any) -> AnyCommand:
    """Valide un ordre reçu par WebSocket ou REST."""
    return Envelope.model_validate({"command": data}).command
