"""F6 : A*, réservations, WHCA*, interblocages, et zéro collision."""

import pytest

from robohive.planning.astar import astar
from robohive.planning.cooperative_astar import cooperative_path
from robohive.planning.deadlock import find_cycles
from robohive.planning.reservation_table import ReservationTable
from robohive.warehouse.layout import load_layout


def test_astar_finds_the_shortest_path():
    layout = load_layout("moyen")
    start, goal = layout.cells["K"][0], layout.cells["P"][0]
    path = astar(start, goal, layout.neighbors.__getitem__, layout.distances_to(goal))
    assert path[-1] == goal and len(path) == layout.distance(start, goal)
    previous = start
    for cell in path:
        assert cell in layout.neighbors[previous]
        previous = cell


def test_astar_avoids_blocked_cells():
    layout = load_layout("moyen")
    start, goal = (2, 10), (30, 10)
    blocked = {(x, 10) for x in range(5, 20)}
    path = astar(start, goal, layout.neighbors.__getitem__, layout.distances_to(goal), blocked)
    assert not blocked & set(path)


@pytest.mark.parametrize("step", [1, 2])
def test_two_robots_crossing_never_share_a_cell(step):
    """Face à face dans un couloir large : les trajets réservés sont compatibles, échanges compris."""
    layout, table = load_layout("moyen"), ReservationTable()
    routes = {}
    for robot, start, goal in (("R01", (2, 10), (20, 10)), ("R02", (20, 10), (2, 10))):
        path = cooperative_path(robot, start, goal, 0, window=30, step=step, neighbors=layout.neighbors.__getitem__,
                                heuristic=layout.distances_to(goal), table=table, forbidden=lambda c, t: False)
        table.reserve(robot, path, 0)
        routes[robot] = path
    a, b = routes["R01"], routes["R02"]
    assert len(a) == len(b) == 31
    assert all(x != y for x, y in zip(a, b, strict=True))
    assert all((a[i], a[i + 1]) != (b[i + 1], b[i]) for i in range(30))


def test_reservations_are_released():
    table = ReservationTable()
    table.reserve("R01", [(1, 1), (1, 2)], 5)
    assert not table.is_free((1, 2), 6, "R02")
    assert table.force("R02", (1, 2), 6, 1) == {"R01"}
    table.release("R01")
    assert table.is_free((1, 1), 5, "R02") and not table.is_free((1, 2), 6, "R01")


def test_cycle_detection():
    assert find_cycles({"A": "B", "B": "C", "C": "A", "D": "A"}) == [frozenset("ABC")]
    assert find_cycles({"A": "B", "B": "C"}) == []


@pytest.mark.parametrize("strategy", ["reactive", "negotiation", "cooperative"])
@pytest.mark.parametrize("scenario", ["interblocage", "panne_robot"])
def test_zero_collision_checked_independently(make_engine, scenario, strategy):
    """Contrôle indépendant du moteur : à chaque pas, ni case partagée ni croisement frontal."""
    engine = make_engine(scenario, {"planning": {"strategy": strategy}})
    while engine.tick < 900:
        before = {r.name: r.pos for r in engine.robots.values()}
        engine.step()
        after = {r.name: r.pos for r in engine.robots.values()}
        assert len(set(after.values())) == len(after)
        for a in after:
            for b in after:
                assert a >= b or not (after[a] == before[b] and after[b] == before[a] and after[a] != before[a])
            assert abs(after[a][0] - before[a][0]) + abs(after[a][1] - before[a][1]) <= 1
    assert engine.metrics.counters["collisions"] == 0


def test_deadlocks_appear_in_p0_and_disappear_with_reservations(make_engine):
    """D2 : le plan piège bloque le mode réactif, pas le mode coopératif."""
    results = {}
    for strategy in ("reactive", "cooperative"):
        engine = make_engine("interblocage", {"planning": {"strategy": strategy}})
        summary = engine.run()
        results[strategy] = summary
    assert results["reactive"]["interblocages"] > 5 * max(1, results["cooperative"]["interblocages"])
    assert results["cooperative"]["commandes_emballees"] > 2 * results["reactive"]["commandes_emballees"]
