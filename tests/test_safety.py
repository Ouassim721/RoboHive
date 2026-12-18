"""F11 : la sécurité des humains ne peut pas être contournée."""

from robohive.safety.safety_layer import SafetyLayer, chebyshev, count_collisions


def test_robot_stops_near_a_human():
    layer = SafetyLayer(1, 3)
    assert layer.filter_humans((5, 5), (6, 5), [(7, 5)], 0) == ((5, 5), "stop")


def test_robot_may_move_away_from_a_human():
    layer = SafetyLayer(1, 3)
    target, _ = layer.filter_humans((5, 5), (4, 5), [(6, 5)], 0)
    assert target == (4, 5)


def test_robot_stays_still_while_someone_walks_past_it():
    """Personne sur la même case (5 m de large) : aucun démarrage, même pour s'éloigner."""
    assert SafetyLayer(1, 3).filter_humans((5, 5), (6, 5), [(5, 5)], 0) == ((5, 5), "stop")


def test_robot_slows_down_in_the_halo():
    layer = SafetyLayer(1, 3)
    moves = [layer.filter_humans((5, 5), (6, 5), [(9, 5)], tick)[0] for tick in range(4)]
    assert moves == [(6, 5), (5, 5), (6, 5), (5, 5)]


def test_emergency_stop_freezes_everything():
    layer = SafetyLayer(1, 3)
    layer.emergency_stop = True
    assert layer.filter_humans((5, 5), (6, 5), [], 0) == ((5, 5), "stop")


def test_arbitration_refuses_swaps_and_shared_cells():
    positions = {"A": (1, 1), "B": (2, 1), "C": (3, 1)}
    final, blocked = SafetyLayer.arbitrate(positions, {"A": (2, 1), "B": (1, 1), "C": (2, 1)}, {"A": 1, "B": 0, "C": 2})
    assert count_collisions(positions, final) == 0 and blocked


def test_arbitration_allows_a_convoy():
    positions = {"A": (1, 1), "B": (2, 1), "C": (3, 1)}
    desired = {"A": (2, 1), "B": (3, 1), "C": (4, 1)}
    assert SafetyLayer.arbitrate(positions, desired, {})[0] == desired


def test_collision_counter_sees_collisions():
    """Le détecteur doit lui-même être capable de voir un choc, sinon « 0 collision » ne prouve rien."""
    before = {"A": (1, 1), "B": (2, 1)}
    assert count_collisions(before, {"A": (2, 1), "B": (1, 1)}) == 1
    assert count_collisions(before, {"A": (2, 1), "B": (2, 1)}) == 1


def test_no_robot_enters_the_stop_zone_of_a_walking_human(make_engine):
    """Entrepôt mixte : 3 préparateurs à pied parmi les robots, contrôle à chaque pas."""
    engine = make_engine("panne_robot", {"humans": {"n_pickers": 3}})
    for _ in range(900):
        before = {r.name: r.pos for r in engine.robots.values()}
        engine.step()
        humans = [h.pos for h in engine.humans if h.walking]
        for robot in engine.robots.values():
            if robot.pos != before[robot.name]:
                for human in humans:
                    assert before[robot.name] != human  # personne qui longe le robot : il ne démarre pas
                    near = chebyshev(robot.pos, human)
                    assert near > 1 or near > chebyshev(before[robot.name], human)
    assert engine.metrics.counters["arrets_securite"] > 0
