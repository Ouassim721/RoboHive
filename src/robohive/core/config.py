"""Configuration typée du projet, lue dans des fichiers YAML.

Rôle : aucune constante magique dans le code (§13.8). Une simulation = `configs/default.yaml`
+ un scénario de `configs/scenarios/` + d'éventuelles surcharges (interface, campagnes Ray).
Pydantic vérifie les types et refuse les clés inconnues : une faute de frappe est signalée aussitôt.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[3]
CONFIGS = ROOT / "configs"

Allocation = Literal["fifo", "nearest", "hungarian", "cnp", "batch_auction", "human_dispatcher", "manual"]
Planning = Literal["reactive", "negotiation", "cooperative"]
EnergyPolicyName = Literal["threshold", "opportunistic", "predictive", "rl"]
Mode = Literal["manual", "robots", "hybrid"]


class Strict(BaseModel):
    """Base commune : toute clé inconnue est une erreur."""

    model_config = ConfigDict(extra="forbid")


class FleetConfig(Strict):
    """Flotte de robots."""

    n_robots: int = 12
    n_chargers: int | None = Field(None, ge=2)  # places de recharge utilisées (toutes celles du plan par défaut)
    capacity_units: int = 14
    capacity_orders: int = 3
    capacity_parcels: int = 4
    queue_length: int = 1
    initial_soc: tuple[float, float] = (55.0, 95.0)


class BatteryConfig(Strict):
    """Consommation et recharge, en points de pourcentage par pas."""

    capacity_kwh: float = 2.0
    drain_idle: float = 0.006
    drain_move: float = 0.055
    drain_loaded: float = 0.075
    drain_work: float = 0.030
    charge_fast: float = 0.42
    knee: float = 80.0
    charge_slow_end: float = 0.06
    critical: float = 8.0


class EnergyConfig(Strict):
    """Politique de recharge et tarifs."""

    policy: EnergyPolicyName = "predictive"
    q_table: Literal["q_learning", "programmation_dynamique", "federe"] = "q_learning"
    threshold: float = 20.0
    threshold_target: float = 100.0
    opportunistic_below: float = 75.0
    opportunistic_target: float = 88.0
    lookahead_hours: float = 2.5
    min_available_ratio: float = 0.75
    peak_ratio: float = 1.35
    offpeak_hours: tuple[float, float] = (22.0, 7.0)
    price_peak: float = 0.25
    price_offpeak: float = 0.15


class AllocationConfig(Strict):
    """Stratégie d'allocation et paramètres du Contract Net."""

    strategy: Allocation = "batch_auction"
    cycle_ticks: int = 3
    bid_window_ticks: int = 3
    max_parallel_cfp: int = 8
    confirm_timeout_ticks: int = 12
    battery_weight: float = 0.9
    urgency_weight: float = 0.35
    batch_max_detour: int = 14
    election_silence_ticks: int = 25


class PlanningConfig(Strict):
    """Planification de chemins."""

    strategy: Planning = "cooperative"
    window: int = 16
    replan_every: int = 8
    negotiation_after_ticks: int = 5
    yield_ticks: int = 8
    deadlock_after_ticks: int = 10
    recovery_after_ticks: int = 30


class PeakConfig(Strict):
    """Pic de commandes : à partir de `hour`, pendant `duration` heures, demande multipliée."""

    hour: float
    duration: float = 1.0
    factor: float = 3.0
    announced: bool = True


class OrdersConfig(Strict):
    """Flux de commandes."""

    rate_per_hour: float = 23.0
    multiplier: float = 1.0
    peaks: list[PeakConfig] = Field(default_factory=list)
    priority_mix: dict[str, float] = Field(
        default_factory=lambda: {"standard": 0.70, "premium": 0.18, "express": 0.12})
    max_lines: int = 4
    max_open_tasks: int = 400


class TrucksConfig(Strict):
    """Camions entrants (heures d'arrivée) et sortants (une tournée par transporteur)."""

    inbound_hours: list[float] = Field(default_factory=lambda: [6.2, 8.0, 10.5, 13.5, 16.0])
    inbound_pallets: int = 7
    pallet_units: int = 24
    inbound_delay_minutes: float = 12.0
    outbound_every_hours: float = 2.0
    min_lead_minutes: dict[str, float] = Field(
        default_factory=lambda: {"standard": 75.0, "premium": 50.0, "express": 30.0})


class HumansConfig(Strict):
    """Effectifs et physiologie simplifiée."""

    n_pickers: int = 0
    n_technicians: int = 1
    n_quality: int = 1
    n_station_operators: int = 4
    n_supervisors: int = 1
    speed: float = 0.55
    cart_slowdown: float = 0.7
    cart_orders: int = 2
    cart_units: int = 16
    fatigue_per_cell: float = 0.00022
    fatigue_per_tick: float = 0.00006
    fatigue_recovery: float = 0.006
    fatigue_speed_loss: float = 0.35
    error_base: float = 0.006
    error_fatigue: float = 0.035
    break_every_hours: float = 2.5
    break_minutes: float = 15.0
    halo_stop: int = 1
    halo_slow: int = 3
    decision_ticks: int = 3
    visible_tasks: int = 6
    orders_per_picker_hour: float = 3.1  # cadence mesurée en mode manuel (campagne `capacite`)
    target_occupancy: float = 0.75


class WorkConfig(Strict):
    """Durées des gestes, en pas."""

    lift: int = 2
    robot_pick: int = 5
    human_pick: int = 2
    drop: int = 2
    unload: int = 4
    store: int = 3
    pack_human: int = 6
    pack_auto: int = 10
    robot_pick_failure: float = 0.04
    repair: int = 36
    boost: int = 18
    quality_check: int = 8
    misplaced_search: int = 24


class NetworkConfig(Strict):
    """Réseau imparfait simulé."""

    latency_ticks: int = 0
    loss: float = 0.0
    partition: list[str] = Field(default_factory=list)


class VisionConfig(Strict):
    """Reconnaissance des articles de mode à la réception."""

    enabled: bool = True
    threshold: float = 0.80


class FailuresConfig(Strict):
    """Pannes aléatoires : temps moyen entre deux pannes d'un robot, en heures (0 = jamais)."""

    robot_mtbf_hours: float = 0.0


class ScenarioEvent(Strict):
    """Événement programmé (panne, blocage...) à une heure donnée."""

    hour: float
    type: Literal["robot_breakdown", "station_down", "station_up", "aisle_blocked", "aisle_cleared",
                  "central_down", "central_up", "network_loss", "truck_arrival", "order_burst"]
    target: str | None = None
    value: float | None = None
    duration_hours: float | None = None


class SimConfig(Strict):
    """Configuration complète d'une simulation."""

    name: str = "defaut"
    description: str = ""
    seed: int = 1
    layout: str = "moyen"
    start_hour: float = 6.0
    duration_hours: float = 16.0
    tick_seconds: float = 10.0
    cell_meters: float = 5.0
    weekday: int = 3
    month: int = 11
    mode: Mode = "hybrid"
    bus: Literal["local", "spade"] = "local"
    slotting: Literal["random", "abc", "abc_assoc"] = "abc_assoc"
    initial_fill: tuple[float, float] = (0.55, 0.95)
    fleet: FleetConfig = Field(default_factory=FleetConfig)
    battery: BatteryConfig = Field(default_factory=BatteryConfig)
    energy: EnergyConfig = Field(default_factory=EnergyConfig)
    allocation: AllocationConfig = Field(default_factory=AllocationConfig)
    planning: PlanningConfig = Field(default_factory=PlanningConfig)
    orders: OrdersConfig = Field(default_factory=OrdersConfig)
    trucks: TrucksConfig = Field(default_factory=TrucksConfig)
    humans: HumansConfig = Field(default_factory=HumansConfig)
    work: WorkConfig = Field(default_factory=WorkConfig)
    network: NetworkConfig = Field(default_factory=NetworkConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    failures: FailuresConfig = Field(default_factory=FailuresConfig)
    events: list[ScenarioEvent] = Field(default_factory=list)


def deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Fusionne deux dictionnaires : les valeurs de `extra` l'emportent, niveau par niveau."""
    merged = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def read_yaml(path: Path) -> dict[str, Any]:
    """Lit un fichier YAML (dictionnaire vide si le fichier est vide)."""
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def list_scenarios() -> list[str]:
    """Noms des scénarios disponibles."""
    return sorted(p.stem for p in (CONFIGS / "scenarios").glob("*.yaml"))


def load_config(scenario: str | None = None, overrides: dict[str, Any] | None = None) -> SimConfig:
    """Charge défaut + scénario + surcharges et valide l'ensemble.

    Le nom du scénario est comparé à la liste connue : il vient parfois de l'interface web et ne doit
    pas permettre de lire un fichier arbitraire.
    """
    data = read_yaml(CONFIGS / "default.yaml")
    if scenario:
        if scenario not in list_scenarios():
            raise ValueError(f"Scénario inconnu : {scenario}")
        data = deep_merge(data, read_yaml(CONFIGS / "scenarios" / f"{scenario}.yaml"))
        data["name"] = scenario
    return SimConfig.model_validate(deep_merge(data, overrides or {}))
