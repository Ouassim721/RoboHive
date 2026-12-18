"""F1 : plans d'entrepôt."""

import time

import pytest

from robohive.core.config import CONFIGS, load_config
from robohive.warehouse.layout import ONE_WAY, Layout, load_layout

LAYOUTS = sorted(p.stem for p in (CONFIGS / "layouts").glob("*.yaml"))


@pytest.mark.parametrize("name", LAYOUTS)
def test_every_place_is_reachable(name):
    """Critère F1 : tout emplacement est atteignable et quittable."""
    assert load_layout(name).check_connectivity() == []


@pytest.mark.parametrize("name", LAYOUTS)
def test_layout_loads_in_less_than_a_second(name):
    start = time.perf_counter()
    load_layout.__wrapped__(name)
    assert time.perf_counter() - start < 1.0


def test_connectivity_check_detects_a_trap():
    """Une étagère enfermée derrière un poste doit être signalée (régression : plan interblocage)."""
    trapped = Layout("piege", ["#######", "#.K...#", "#a##..#", "#######"])
    assert any("étagère" in p for p in trapped.check_connectivity())


def test_one_way_aisles_cannot_be_taken_backwards():
    layout = load_layout("moyen")
    for symbol, (dx, dy) in ONE_WAY.items():
        for cell in layout.cells.get(symbol, []):
            assert all(t == (cell[0] + dx, cell[1] + dy) for t in layout.neighbors[cell])


def test_distance_is_zero_at_goal_and_consistent():
    layout = load_layout("moyen")
    goal = layout.cells["P"][0]
    table = layout.distances_to(goal)
    assert table[goal] == 0
    for cell, d in table.items():
        if 0 < d and layout.is_floor(cell):
            # Un poste voisin n'est jamais traversé : il ne compte que s'il est la destination.
            usable = [n for n in layout.neighbors[cell] if n == goal or layout.is_floor(n)]
            assert min(table.get(n, 10**6) for n in usable) == d - 1


def test_unknown_names_are_rejected():
    with pytest.raises(ValueError):
        load_config("../../secret")
    with pytest.raises(ValueError):
        load_layout("inconnu")
