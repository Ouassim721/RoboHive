"""Photographie de la simulation, envoyée à l'interface.

[Cours SMA — défi « débogage et monitoring » de l'IAD] Le moteur ignore tout de l'affichage : ce module lit
son état et le traduit en JSON. Deux rythmes pour rester fluide :
- `fast_state` à chaque image : positions, intentions, chemins, enchères, camions ;
- `slow_state` deux fois par seconde : stock, commandes, messages, indicateurs, courbes.
"""

from __future__ import annotations

from typing import Any

from robohive.agents.robot import RobotAgent
from robohive.core.engine import WarehouseEngine
from robohive.orders.orders import OrderStatus, TaskKind

AUCTION_VISIBLE = 14      # pas pendant lesquels une enchère reste affichée
NEGOTIATION_VISIBLE = 8
PATH_LIMIT = 60


def static_state(engine: WarehouseEngine) -> dict[str, Any]:
    """Ce qui ne change pas : plan, étagères et produits, capacités."""
    shelves = [{"id": s.spot.id, "cell": s.spot.cell, "category": s.spot.category, "sku": engine.catalog[s.sku].name,
                "capacity": s.capacity} for s in engine.inventory.shelves]
    layout = engine.layout.to_dict() | {"shelves": shelves}
    config = engine.config
    return {"layout": layout, "scenario": config.name, "description": config.description, "seed": config.seed,
            "start_hour": config.start_hour, "duration_hours": config.duration_hours,
            "tick_seconds": config.tick_seconds, "halo": [config.humans.halo_stop, config.humans.halo_slow],
            "forecast": engine.forecast.day_curve(), "forecast_model": engine.forecast.model_name,
            "staffing": engine.forecast.staffing(),
            "offpeak": config.energy.offpeak_hours, "bus": config.bus}


def _cargo(engine: WarehouseEngine, carrier) -> dict[str, Any] | None:
    """Ce que porte un transporteur : type et catégorie (pour la couleur de l'icône)."""
    cargo = carrier.cargo
    if cargo.pallet:
        return {"kind": "palette", "category": engine.catalog[cargo.pallet.sku].category, "n": cargo.pallet.units}
    if cargo.items:
        sku = next(iter(next(iter(cargo.items.values()))), None)
        return {"kind": "articles", "category": engine.catalog[sku].category if sku is not None else None,
                "n": cargo.units}
    if cargo.parcels:
        return {"kind": "colis", "category": None, "n": len(cargo.parcels)}
    return None


def _robot(engine: WarehouseEngine, robot: RobotAgent) -> dict[str, Any]:
    """Un robot, vu de l'extérieur."""
    return {"id": robot.name, "x": robot.pos[0], "y": robot.pos[1], "state": robot.state.value,
            "soc": round(robot.battery.soc, 1), "say": robot.intention, "cargo": _cargo(engine, robot),
            "path": engine.traffic.planned_path(robot)[:PATH_LIMIT], "safety": robot.safety,
            "working": robot.working, "blocked_by": engine.traffic.blocked_by.get(robot.name),
            "task": robot.task.label() if robot.task else None, "free": robot.available and robot.task is None}


def _human(engine: WarehouseEngine, person) -> dict[str, Any]:
    """Une personne : rôle, position, activité."""
    body = getattr(person, "body", None)
    return {"id": person.name, "role": person.role, "x": person.pos[0], "y": person.pos[1], "say": person.intention,
            "walking": person.walking, "fatigue": round(body.fatigue, 3) if body else 0.0,
            "cargo": _cargo(engine, person) if hasattr(person, "cargo") else None}


def _trucks(engine: WarehouseEngine) -> dict[str, Any]:
    """Camions à quai, en attente et au départ, avec leurs comptes à rebours (en minutes)."""
    dock, to_minutes = engine.dock_manager, engine.config.tick_seconds / 60
    inbound = []
    for i, number in enumerate(dock.docks):
        truck = dock.trucks.get(number) if number else None
        inbound.append({"dock": i, "name": truck.name, "left": len(truck.pallets), "total": truck.total}
                       if truck else None)
    coming = [t.arrival for t in dock.trucks.values() if t.state == "en_route"]
    outbound = [{"dock": t.carrier, "name": t.name, "present": t.present, "parcels": len(t.parcels),
                 "leaves_in": round(max(0, t.departure - engine.tick) * to_minutes)} for t in dock.outbound]
    return {"in": inbound, "waiting": len(dock.waiting), "out": outbound,
            "next_in": round((min(coming) - engine.tick) * to_minutes) if coming else None}


def _auctions(engine: WarehouseEngine) -> list[dict[str, Any]]:
    """Enchères en cours ou tout juste conclues."""
    protocol = getattr(engine.allocator, "protocol", None)
    if protocol is None:
        return []
    recent = [a for a in protocol.recent if engine.tick - (a.awarded_at or a.opened) <= AUCTION_VISIBLE]
    return [a.to_dict() for a in [*protocol.auctions.values(), *recent]]


def fast_state(engine: WarehouseEngine) -> dict[str, Any]:
    """État dessiné à chaque image."""
    tick, traffic = engine.tick, engine.traffic
    buffers = [{"cell": p.cell, "category": engine.catalog[p.sku].category}
               for p in engine.inventory.pallets.values() if p.cell is not None]
    reserved = [[*cell, t - tick, robot] for cell, t, robot in traffic.table.upcoming(tick)]
    return {
        "tick": tick, "clock": engine.clock.label(), "hour": round(engine.clock.hour, 4), "ended": engine.finished,
        "robots": [_robot(engine, r) for r in engine.robots.values()],
        "humans": [_human(engine, h) for h in engine.humans],
        "trucks": _trucks(engine), "pallets": buffers, "reserved": reserved, "spills": list(traffic.spills),
        "auctions": _auctions(engine),
        "negotiations": [n for n in traffic.negotiations if tick - n["tick"] <= NEGOTIATION_VISIBLE],
        "stations": [{"id": s.name, "cells": s.spots, "online": s.online, "busy": len(s.assigned),
                      "queue": [q[2] for q in s.queue]} for s in engine.stations],
        "packing": [{"id": s.name, "cell": s.seat, "waiting": len(s.waiting), "current": s.current,
                     "output": len(s.output), "human": s.operator is not None} for s in engine.packing_stations],
        "central_down": engine.central_down, "initiator": engine.initiator,
        "emergency": traffic.safety.emergency_stop, "loss": engine.config.network.loss,
        "strategy": {"allocation": engine.allocator.name, "planning": traffic.config.strategy,
                     "energy": engine.energy_policy.name, "mode": engine.config.mode},
    }


def _orders(engine: WarehouseEngine, limit: int = 60) -> list[dict[str, Any]]:
    """Flux des commandes : celles à traiter (les plus urgentes d'abord), les chargées, puis les dernières expédiées."""
    to_minutes = engine.config.tick_seconds / 60
    active, shipped = [], []
    for order in engine.inventory.orders.values():
        (shipped if order.status is OrderStatus.SHIPPED else active).append(order)
    active.sort(key=lambda o: (o.status is OrderStatus.LOADED, o.deadline))
    return [{"id": o.id, "status": o.status.value, "priority": o.priority, "robot": o.robot, "units": o.units,
             "lines": len(o.lines), "station": o.station, "late": o.late or (o.shipped_at is None
                                                                            and o.deadline < engine.tick),
             "deadline": engine.clock.label(o.deadline), "left": round((o.deadline - engine.tick) * to_minutes)}
            for o in [*active[:limit], *shipped[-12:][::-1]]]


def _tasks(engine: WarehouseEngine, limit: int = 30) -> list[dict[str, Any]]:
    """Missions ouvertes, les plus urgentes d'abord (utilisées aussi par « Défiez l'IA »)."""
    tasks = sorted(engine.inventory.open_tasks(), key=engine.urgency, reverse=True)[:limit]
    to_minutes = engine.config.tick_seconds / 60
    return [{"id": t.id, "label": t.label(), "kind": t.kind.value, "cell": t.first_cell, "end": t.stops[-1].cell,
             "units": sum(s.units for s in t.stops) if t.kind is TaskKind.PICK else 0,
             "left": round((t.deadline - engine.tick) * to_minutes)} for t in tasks]


def _detail(robot: RobotAgent, meters: float) -> dict[str, Any]:
    """Fiche d'un robot : croyances, désirs, intention, historique."""
    history = list(robot.soc_history)
    step = max(1, len(history) // 60)
    charge = robot.charge
    return {"beliefs": robot.beliefs, "desires": robot.desires, "queue": [t.label() for t in robot.queue],
            "soc_history": history[::step], "distance_km": round((robot.distance_empty + robot.distance_loaded)
                                                                 * meters / 1000, 2),
            "tasks_done": robot.tasks_done, "charge": f"{charge.station} ({charge.phase})" if charge else None,
            "goal": robot.goal}


def slow_state(engine: WarehouseEngine) -> dict[str, Any]:
    """État des panneaux, plus lourd et rafraîchi moins souvent."""
    meters = engine.config.cell_meters
    return {
        "fill": [round(s.fill, 2) for s in engine.inventory.shelves],
        "reserved_stock": [s.reserved for s in engine.inventory.shelves],
        "orders": _orders(engine), "tasks": _tasks(engine), "open_count": engine.open_count,
        "events": [{"id": e.id, "clock": e.clock, "tick": e.tick, "kind": e.kind, "text": e.text}
                   for e in list(engine.events.events)[-120:]],
        "messages": [{"id": m.id, "tick": m.tick, "act": m.performative.value, "from": m.sender, "to": m.receiver,
                      "topic": m.ontology, "content": m.content, "conversation": m.conversation_id}
                     for m in list(engine.bus.history)[-150:]],
        "kpi": engine.metrics.live(), "series": engine.metrics.series,
        "heat": [[*cell, n] for cell, n in engine.traffic.heat.items()],
        "receptions": engine.dock_manager.receptions[-8:],
        "details": {r.name: _detail(r, meters) for r in engine.robots.values()},
        "demand_ratio": round(engine.forecast.ratio(engine.clock.hour), 3),
        "peak": engine.forecast.peak(engine.clock.hour, engine.config.energy.lookahead_hours),
    }
