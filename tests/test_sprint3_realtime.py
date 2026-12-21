import re
import time

import pytest

from app.extensions import socketio
from app.models.database import Database
from app.models.gamemodels import Game

games = Game()


def sock(app, client):
    return socketio.test_client(app, flask_test_client=client)


def wait_for(sockets, event, timeout=8, keep=None):
    """Poll a test socket until `event` arrives. Returns its first argument."""
    if not isinstance(sockets, list):
        sockets = [sockets]
    end = time.time() + timeout
    seen = keep if keep is not None else []
    while time.time() < end:
        for s in sockets:
            seen.extend(s.get_received())
        for message in seen:
            if message["name"] == event:
                seen.remove(message)
                return message["args"][0]
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {event!r}; saw {[m['name'] for m in seen]}")


def make_lobby(make_user, app, players=2, name="Pl"):
    """Creates a private lobby with N players, all connected by socket."""
    host, _ = make_user(name + "H")
    r = host.post("/play/create", data={"rounds": 2, "time_limit": 30, "max_players": 4})
    code = re.search(r"/lobby/([A-Z0-9]{6})", r.headers["Location"]).group(1)
    clients, sockets = [host], [sock(app, host)]
    for i in range(players - 1):
        guest, _ = make_user(f"{name}G{i}")
        guest.post("/play/join", data={"code": code})
        clients.append(guest)
        sockets.append(sock(app, guest))
    for s in sockets:
        assert s.emit("join_lobby", {"code": code}, callback=True)["ok"]
    return code, clients, sockets


def test_anonymous_socket_is_refused(app, make_client):
    assert not socketio.test_client(app, flask_test_client=make_client()).is_connected()


def test_lobby_chat_ready_and_host_panel(app, make_user):
    code, (host, guest), (hs, gs) = make_lobby(make_user, app, name="Chat")
    state = wait_for(hs, "lobby_state")
    assert state["host_id"] and len(state["players"]) == 2

    # chat reaches everybody and is stored for late joiners
    assert gs.emit("chat_message", {"code": code, "message": "  hello <b>team</b>  "}, callback=True)["ok"]
    msg_h = wait_for(hs, "chat_message")
    msg_g = wait_for(gs, "chat_message")
    assert msg_h["message"] == "hello <b>team</b>" == msg_g["message"]   # raw text; client uses textContent
    assert not gs.emit("chat_message", {"code": code, "message": "   "}, callback=True)["ok"]

    late = sock(app, guest)
    late.emit("join_lobby", {"code": code})
    history = wait_for(late, "chat_history")
    assert [m["message"] for m in history["messages"]] == ["hello <b>team</b>"]

    # ready system: host is always ready, guest must confirm
    state = wait_for(hs, "lobby_state", keep=[])
    assert not state["can_start"] or all(p["ready"] for p in state["players"])
    assert not hs.emit("start_game", {"code": code}, callback=True)["ok"]       # guest not ready
    gs.emit("set_ready", {"code": code, "ready": True})
    game = games.find_by_code(code)
    assert all(p["is_ready"] for p in games.players(game["id"]))

    # host settings panel: only the host may change settings; changes reset ready
    deny = gs.emit("update_settings", {"code": code, "rounds": 3, "time_limit": 20, "max_players": 4},
                   callback=True)
    assert deny == {"ok": False, "error": "Only the host can do that."}
    for bad in ({"rounds": 0, "time_limit": 20, "max_players": 4},
                {"rounds": 3, "time_limit": 9999, "max_players": 4},
                {"rounds": 3, "time_limit": 20, "max_players": 1}):          # below current player count
        assert not hs.emit("update_settings", {"code": code, **bad}, callback=True)["ok"]
    assert hs.emit("update_settings", {"code": code, "rounds": 3, "time_limit": 20, "max_players": 4},
                   callback=True)["ok"]
    game = games.find_by_code(code)
    assert (game["rounds_total"], game["time_limit"], game["max_players"]) == (3, 20, 4)
    guest_row = [p for p in games.players(game["id"]) if p["user_id"] != game["host_id"]][0]
    assert guest_row["is_ready"] == 0

    # kick
    guest_id = guest_row["user_id"]
    assert hs.emit("kick_player", {"code": code, "user_id": guest_id}, callback=True)["ok"]
    assert wait_for(gs, "kicked")["code"] == code
    assert not games.has_player(game["id"], guest_id)
    assert not hs.emit("kick_player", {"code": code, "user_id": game["host_id"]}, callback=True)["ok"]

    # outsiders cannot use the lobby
    outsider, _ = make_user("Outsider")
    os_ = sock(app, outsider)
    assert not os_.emit("join_lobby", {"code": code}, callback=True)["ok"]
    assert not os_.emit("chat_message", {"code": code, "message": "hi"}, callback=True)["ok"]

