"""F2 et F4 : catalogue, commandes, camions."""

import numpy as np

from robohive.core.config import load_config
from robohive.learning.slotting.assign import assign_skus, shelf_costs
from robohive.orders.calibration import load_calibration
from robohive.orders.catalog import build_catalog
from robohive.orders.generator import OrderGenerator, hourly_profile
from robohive.warehouse.layout import load_layout


def catalog():
    return build_catalog(tuple(s.category for s in load_layout("moyen").shelves))


def test_calibration_comes_from_real_sales():
    data = load_calibration()
    assert data["n_orders"] > 30_000
    assert "UCI" in data["source"]
    assert abs(sum(data["hourly"]) - 1) < 0.01


def test_popularity_follows_pareto():
    """Les 20 % de produits les plus vendus pèsent bien plus que 20 % des ventes."""
    popularity = np.sort(catalog().probabilities)[::-1]
    assert abs(popularity.sum() - 1) < 1e-9
    assert popularity[: len(popularity) // 5].sum() > 0.3
    assert load_calibration()["pareto_top20_share"] > 0.6


def test_same_seed_gives_same_orders():
    """§9.2 : même graine = même flux de commandes."""
    def flow(seed):
        generator = OrderGenerator(load_config("journee_type", {"seed": seed}), catalog(), 4)
        return [generator.draw() for _ in range(50)]

    assert flow(3) == flow(3)
    assert flow(3) != flow(4)


def test_order_flow_does_not_depend_on_strategy(make_engine):
    """Deux stratégies différentes doivent recevoir exactement les mêmes commandes."""
    flows = []
    for strategy in ("fifo", "batch_auction"):
        engine = make_engine("journee_type", {"allocation": {"strategy": strategy}, "seed": 5})
        engine.run(3)
        orders = engine.inventory.orders.values()
        flows.append([(o.created, o.lines, o.priority, o.carrier, o.deadline) for o in orders])
    assert flows[0] == flows[1]


def test_peak_multiplies_the_rate():
    config = load_config("black_friday")
    generator = OrderGenerator(config, catalog(), 4)
    calm = OrderGenerator(load_config("black_friday", {"orders": {"peaks": []}}), catalog(), 4)
    assert generator.rate(14.5) == 5 * calm.rate(14.5)
    assert abs(hourly_profile()[6:22].mean() - 1) < 1e-9


def test_slotting_keeps_categories_and_improves_distance():
    layout, cat = load_layout("moyen"), catalog()
    costs = shelf_costs(layout)

    def expected_distance(method):
        assignment = assign_skus(method, layout, cat, np.random.default_rng(0))
        assert sorted(assignment) == list(range(len(cat)))
        assert all(cat[sku].category == shelf.category for sku, shelf in zip(assignment, layout.shelves, strict=True))
        return sum(cat[sku].popularity * costs[i] for i, sku in enumerate(assignment))

    assert expected_distance("abc") < expected_distance("random")


def test_trucks_leave_on_schedule(make_engine):
    engine = make_engine("arrivee_massive")
    engine.run()
    assert all(t.state == "parti" for t in engine.dock_manager.trucks.values())
    pallets = sum(t.total for t in engine.dock_manager.trucks.values())
    assert pallets == len(engine.dock_manager.trucks) * engine.config.trucks.inbound_pallets  # jamais à quai deux fois
    shipped = [o for o in engine.inventory.orders.values() if o.shipped_at is not None]
    assert shipped and all(o.late == (o.shipped_at > o.deadline) for o in shipped)
