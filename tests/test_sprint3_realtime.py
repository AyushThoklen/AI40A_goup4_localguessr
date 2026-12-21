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

