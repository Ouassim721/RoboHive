"""API : ordres validés, images diffusées, écran partagé, défi, replay."""

import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from robohive.api import replay
from robohive.api.schemas import StartCommand, parse_command
from robohive.api.server import app
from robohive.api.session import Session, chapter_ticks, load_chapters


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def send(client, **command):
    return client.post("/api/command", json=command)


def test_meta_lists_scenarios(client):
    data = client.get("/api/meta").json()
    assert "black_friday" in [s["name"] for s in data["scenarios"]] and data["chapters"]


def test_websocket_streams_the_simulation(client):
    with client.websocket_connect("/ws") as socket:
        first, frame = socket.receive_json(), socket.receive_json()
        assert first["type"] == "init" and first["worlds"][0]["layout"]["rows"]
        robots = frame["worlds"][0]["fast"]["robots"]
        assert len(robots) == 12 and all(r["say"] and r["state"] for r in robots)
        socket.send_json({"type": "time", "step": 5})
        assert socket.receive_json()["worlds"][0]["fast"]["tick"] == 5
        socket.send_json({"type": "time", "speed": 20, "paused": False})
        ticks = [socket.receive_json()["worlds"][0]["fast"]["tick"] for _ in range(6)]
        assert ticks == sorted(ticks) and ticks[-1] > 5


@pytest.mark.parametrize("command", [
    {"type": "start", "scenario": "../../secret"}, {"type": "time", "speed": 9999}, {"type": "inconnu"},
    {"type": "start", "scenario": "journee_type", "robots": 5000}, {"type": "replay", "name": "../../x"},
    {"type": "action", "action": "rm"}, {"type": "chapter", "index": 19}])
def test_bad_commands_are_rejected(client, command):
    assert client.post("/api/command", json=command).status_code == 422


def test_foreign_pages_cannot_drive_the_demo(client):
    assert client.get("/api/meta", headers={"host": "evil.example"}).status_code == 400
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(
            "/ws", headers={"origin": "http://evil.example"}) as socket:
        socket.receive_json()


def test_live_actions_and_strategies(client):
    send(client, type="time", step=200)
    changes = {"allocation": "hungarian", "planning": "reactive", "energy": "threshold"}
    assert send(client, type="strategy", **changes).status_code == 200
    for action in ("robot_breakdown", "order_burst", "central_down", "central_up", "station_down", "add_robot",
                   "remove_robot", "emergency_on", "emergency_off", "truck_arrival"):
        assert send(client, type="action", action=action).status_code == 200, action
    assert send(client, type="action", action="network_loss", value=0.2).status_code == 200
    send(client, type="time", step=100)
    fast = client.get("/api/state").json()["worlds"][0]["fast"]
    assert fast["strategy"]["allocation"] == "hungarian" and fast["loss"] == 0.2


def test_split_screen_gives_both_worlds_the_same_orders():
    session = Session()
    session.handle(StartCommand(type="start", scenario="journee_type", view="split"))
    session.advance(400)
    left, right = (w.engine for w in session.worlds)
    assert left.allocator.name == "fifo" and right.allocator.name == "batch_auction"
    assert [o.lines for o in left.inventory.orders.values()] == [o.lines for o in right.inventory.orders.values()]


def test_challenge_lets_a_person_assign_tasks():
    session = Session()
    session.handle(StartCommand(type="start", scenario="defiez_ia", view="challenge"))
    session.advance(120)
    world = session.frame(slow=True)["worlds"][0]
    task, robot = world["slow"]["tasks"][0], next(r for r in world["fast"]["robots"] if r["free"])
    session.handle(parse_command({"type": "assign", "task": task["id"], "robot": robot["id"]}))
    session.advance(4)
    assert session.worlds[0].engine.robots[robot["id"]].task.id == task["id"]


def test_replay_shows_exactly_what_was_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "REPLAYS", tmp_path)
    session = Session()
    replay.record(session, 30, "essai")
    session.handle(parse_command({"type": "replay", "name": "essai"}))
    session.advance(10)
    original = Session()
    original.advance(10)
    assert session.frame(False)["worlds"] == json.loads(json.dumps(original.frame(False)["worlds"]))
    with pytest.raises(ValueError, match="replay"):
        session.handle(parse_command({"type": "action", "action": "order_burst"}))


@pytest.mark.parametrize("index", range(len(load_chapters())))
def test_every_chapter_runs(index):
    session = Session()
    session.handle(parse_command({"type": "chapter", "index": index}))
    session.advance(chapter_ticks(load_chapters()[index]))
    assert session.captions[-1]["tick"] <= session.worlds[-1].engine.tick
    assert not session.agenda
    for world in session.worlds:
        assert world.engine.metrics.counters["collisions"] == 0


def test_cutting_the_server_only_stops_the_centralised_side():
    """Chapitre « On coupe le serveur central » : à gauche plus aucune mission attribuée, à droite tout continue."""
    index = next(i for i, c in enumerate(load_chapters()) if "serveur central" in c["title"])
    session = Session()
    session.handle(parse_command({"type": "chapter", "index": index}))
    left, right = (w.engine for w in session.worlds)
    assert left.allocator.centralized and not right.allocator.centralized
    session.advance(80)
    assert left.central_down and right.central_down
    before = [e.metrics.counters["taches_attribuees"] for e in (left, right)]
    session.advance(240)
    after = [e.metrics.counters["taches_attribuees"] for e in (left, right)]
    assert after[0] == before[0] and after[1] > before[1]
    session.close()
