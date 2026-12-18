"""Intégration : chaque scénario du §8 s'exécute vraiment, sans collision ni perte de stock."""

import pytest

from robohive.core.config import list_scenarios


@pytest.mark.parametrize("scenario", list_scenarios())
def test_scenario_runs(make_engine, scenario):
    engine = make_engine(scenario)
    summary = engine.run(6)
    assert summary["collisions"] == 0
    assert summary["ecart_stock"] == 0
    assert summary["commandes_emballees"] > 0


@pytest.mark.parametrize("mode", ["manual", "robots", "hybrid"])
def test_modes(make_engine, mode):
    """F12 : les trois modes fonctionnent ; seuls les préparateurs du mode manuel marchent beaucoup."""
    pickers = 12 if mode == "manual" else 0
    engine = make_engine("manuel_vs_hybride_vs_robots", {"mode": mode, "humans": {"n_pickers": pickers}})
    summary = engine.run(4)
    assert summary["commandes_emballees"] > 20 and summary["ecart_stock"] == 0
    assert (summary["marche_par_preparateur_km"] > 1) == (mode == "manual")


def test_same_seed_is_reproducible(make_engine):
    results = [make_engine("panne_robot", {"seed": 9}).run(2) for _ in range(2)]
    assert results[0] == results[1]


def test_breakdown_is_repaired_and_task_reallocated(make_engine):
    """F13 : panne, réallocation, intervention du technicien."""
    engine = make_engine("panne_robot")
    engine.run(1.5)  # panne à 1 h, puis environ 16 min de trajet et de réparation
    kinds = engine.events.counts
    assert engine.metrics.counters["pannes_robot"] == 1 and engine.metrics.counters["reallocations"] >= 1
    assert kinds["maintenance"] >= 2
    assert not any(r.broken for r in engine.robots.values())


def test_central_crash_stops_hungarian_but_not_contract_net(make_engine):
    """D5 : point unique de défaillance contre élection d'un pair."""
    done = {}
    for strategy in ("hungarian", "cnp"):
        engine = make_engine("panne_serveur_central", {"allocation": {"strategy": strategy}})
        engine.run(2.5)
        before = engine.metrics.counters["taches_attribuees"]
        engine.run(1.2)
        assert engine.central_down
        done[strategy] = engine.metrics.counters["taches_attribuees"] - before
    assert done["hungarian"] == 0
    assert done["cnp"] > 10
    assert engine.metrics.counters["elections"] >= 1


def test_blocked_aisle_is_avoided(make_engine):
    engine = make_engine("allee_bloquee")
    engine.run(1.02)
    assert engine.traffic.spills
    while engine.traffic.spills:
        engine.step()
        assert not any(r.pos in engine.traffic.spills for r in engine.robots.values())
        assert engine.tick < 1500, "l'allée n'a jamais été dégagée"


def test_fleet_can_change_live(make_engine):
    engine = make_engine("panne_robot")
    engine.run(0.5)
    robot = engine.add_robot()
    engine.run(0.5)
    assert robot.name in engine.robots and engine.remove_robot("R01")
    engine.run(0.5)
    assert engine.inventory.check_integrity() == 0 and "R01" not in engine.robots


def test_technician_gets_through_a_queue_of_robots(make_engine):
    """Une file de robots arrêtés dans une allée n'empêche pas le technicien de réparer celui qui la bloque."""
    for strategy, loss, seed in (("hungarian", 0.0, 3), ("batch_auction", 0.3, 1)):
        engine = make_engine("panne_robot", {"allocation": {"strategy": strategy}, "network": {"loss": loss},
                                             "seed": seed})
        waiting: dict[str, int] = {}
        while not engine.finished:
            engine.step()
            for robot in engine.robots.values():
                waiting[robot.name] = waiting.get(robot.name, 0) + 1 if robot.broken else 0
                assert waiting[robot.name] < engine.clock.ticks(45), f"{robot.name} jamais réparé"
