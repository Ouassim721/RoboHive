"""F5 et F14 : messages, réseau, Contract Net, stratégies."""

import socket
from itertools import permutations

import pytest

from robohive.allocation.base import RobotBelief
from robohive.allocation.factory import STRATEGIES, make_allocator
from robohive.communication.acl import ACLMessage, Performative
from robohive.communication.bus import LocalBus
from robohive.communication.network import NetworkModel
from robohive.core.config import NetworkConfig
from robohive.orders.orders import Stop, TaskKind, TaskState


def message(sender="a", receiver="b"):
    return ACLMessage(Performative.CFP, sender, receiver, {"tache": 1}, conversation_id="c1", reply_with="m1")


def test_acl_round_trip_and_reply():
    original = message()
    assert ACLMessage.from_json(original.to_json()) == original
    answer = original.reply(Performative.PROPOSE, cout=3)
    assert (answer.sender, answer.receiver) == ("b", "a")
    assert answer.conversation_id == "c1" and answer.in_reply_to == "m1"


def test_bus_latency_loss_and_partition():
    def delivered(config, sender="a", receiver="b"):
        bus = LocalBus(NetworkModel(config, 0))
        bus.register("b")
        bus.send(message(sender, receiver))
        for tick in range(1, 6):
            bus.advance(tick)
            if bus.receive("b"):
                return tick
        return None

    assert delivered(NetworkConfig()) == 1
    assert delivered(NetworkConfig(latency_ticks=2)) == 3
    assert delivered(NetworkConfig(loss=1.0)) is None
    assert delivered(NetworkConfig(partition=["b"])) is None


def test_contract_net_exchanges_the_expected_acts(make_engine):
    engine = make_engine("panne_robot", {"allocation": {"strategy": "cnp"}})
    engine.run(1)
    sent = engine.bus.sent
    for act in ("CFP", "PROPOSE", "ACCEPT_PROPOSAL", "REJECT_PROPOSAL", "AGREE", "INFORM", "QUERY_IF"):
        assert sent[act] > 0, act
    for auction in engine.allocator.protocol.recent:
        if auction.status == "attribuee":
            assert auction.winner in auction.bids


def test_hungarian_is_optimal_on_small_cases(make_engine):
    """Comparaison avec la recherche exhaustive sur 4 robots et 4 tâches."""
    engine = make_engine("journee_type", {"allocation": {"strategy": "hungarian", "urgency_weight": 0.0}})
    stations = [engine.layout.shelves[i].access for i in (3, 60, 110, 180)]
    tasks = [engine.inventory.post_task(TaskKind.PICK, [Stop(cell, "pick", 1)], 0, 999) for cell in stations]
    robots = [RobotBelief(r.name, r.pos, 90, True, 0) for r in list(engine.robots.values())[:4]]
    cost = {(r.name, t.id): engine.layout.distance(r.cell, t.first_cell) for r in robots for t in tasks}
    best = min(sum(cost[r.name, t.id] for r, t in zip(robots, p, strict=True)) for p in permutations(tasks))
    pairs = engine.allocator.assign(tasks, robots)
    assert sum(cost[name, task.id] for task, name in pairs) == best


@pytest.mark.parametrize("strategy", [s for s in STRATEGIES if s != "manual"])
@pytest.mark.parametrize("loss", [0.0, 0.3])
def test_no_task_lost_or_duplicated(make_engine, strategy, loss):
    """Critère F5 : même avec 30 % de messages perdus, chaque commande suit son cours, une seule fois."""
    engine = make_engine("panne_robot", {"allocation": {"strategy": strategy}, "network": {"loss": loss}})
    while engine.tick < 1100:
        engine.step()
        owners = [t.id for r in engine.robots.values() for t in [r.task, *r.queue] if t]
        assert len(owners) == len(set(owners))
    assert engine.inventory.check_integrity() == 0
    held = {t.id for r in engine.robots.values() for t in [r.task, *r.queue] if t}
    for task in engine.inventory.tasks.values():
        assert task.state is TaskState.OPEN or task.id in held, f"tâche {task.id} orpheline"
    in_tasks = {o for t in engine.inventory.tasks.values() for o in t.orders}
    at_stations = {o for s in engine.packing_stations for o in [*s.waiting, *s.output, s.current]}
    for order in engine.inventory.orders.values():
        traced = (order.id in in_tasks or order.id in at_stations or order.id in engine.order_manager.pending
                  or order.status.value in ("chargee", "expediee"))
        assert traced, f"commande {order.id} perdue ({order.status})"


def test_factory_knows_every_strategy(make_engine):
    engine = make_engine()
    assert all(make_allocator(name, engine).name == name for name in STRATEGIES)


def xmpp_available():
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", 5222)) == 0


@pytest.mark.skipif(not xmpp_available(), reason="serveur XMPP non démarré (docker compose up -d xmpp)")
@pytest.mark.xdist_group("spade")
def test_spade_bus_gives_the_same_result_as_local_bus(make_engine):
    """Les agents ont la même logique : seul le transport change, donc le résultat doit être identique."""
    overrides = {"layout": "petit", "fleet": {"n_robots": 4}}
    runs = {}
    for bus in ("local", "spade"):
        engine = make_engine("panne_robot", overrides | {"bus": bus})
        engine.run(0.6)
        assert getattr(engine.bus, "timeouts", 0) == 0
        runs[bus] = (dict(engine.bus.sent), {r.name: r.pos for r in engine.robots.values()})
    assert runs["local"] == runs["spade"]
