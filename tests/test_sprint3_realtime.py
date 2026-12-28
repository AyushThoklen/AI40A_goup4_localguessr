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


def test_full_game_two_players(app, make_user):
    code, (ca, cb), (sa, sb) = make_lobby(make_user, app, name="Full")
    assert sa.emit("update_settings", {"code": code, "rounds": 2, "time_limit": 3, "max_players": 4},
                   callback=True)["ok"]
    sb.emit("set_ready", {"code": code, "ready": True})
    assert sa.emit("start_game", {"code": code}, callback=True)["ok"]
    assert not sa.emit("start_game", {"code": code}, callback=True)["ok"]       # cannot start twice

    wait_for(sa, "game_started"); wait_for(sb, "game_started")
    # the lobby page now bounces to the game page, and the game page serves
    assert ca.get(f"/lobby/{code}").status_code == 302
    assert ca.get(f"/game/{code}").status_code == 200

    ga, gb = sock(app, ca), sock(app, cb)
    assert ga.emit("join_game", {"code": code}, callback=True)["ok"]
    assert gb.emit("join_game", {"code": code}, callback=True)["ok"]

    # ── Round 1: both guess; round ends early ───────────────
    r1 = wait_for([ga], "round_start", keep=[])
    wait_for([gb], "round_start")
    assert r1["number"] == 1 and r1["total"] == 2 and r1["time_limit"] == 3
    assert not ga.emit("submit_guess", {"code": code, "lat": 999, "lng": 0}, callback=True)["ok"]
    assert not ga.emit("submit_guess", {"code": code, "lat": "x", "lng": 0}, callback=True)["ok"]

    assert ga.emit("submit_guess", {"code": code, "lat": r1["lat"], "lng": r1["lng"]}, callback=True)["ok"]
    assert not ga.emit("submit_guess", {"code": code, "lat": 0, "lng": 0}, callback=True)["ok"]  # only once
    far_lat = -r1["lat"] if abs(r1["lat"]) > 10 else 60
    far_lng = r1["lng"] + 150 if r1["lng"] < 0 else r1["lng"] - 150
    assert gb.emit("submit_guess", {"code": code, "lat": far_lat, "lng": far_lng}, callback=True)["ok"]

    res1 = wait_for([ga], "round_result", keep=[])
    assert res1["round_number"] == 1 and not res1["is_last"]
    by_user = {r["user_id"]: r for r in res1["results"]}
    best = res1["results"][0]
    assert best["score"] == 5000 and best["distance_km"] == 0
    assert res1["results"][1]["score"] < 1000
    assert res1["answer"]["name"] and res1["scoreboard"][0]["placement"] == 1

    # ── Round 2: only A guesses; B runs out of time ─────────
    r2 = wait_for([ga], "round_start", keep=[])
    assert r2["number"] == 2
    assert ga.emit("submit_guess", {"code": code, "lat": r2["lat"] + 0.5, "lng": r2["lng"]}, callback=True)["ok"]
    res2 = wait_for([ga], "round_result", keep=[], timeout=10)
    assert res2["is_last"]
    misses = [r for r in res2["results"] if r["lat"] is None]
    assert len(misses) == 1 and misses[0]["score"] == 0 and misses[0]["distance_km"] is None
    assert not gb.emit("submit_guess", {"code": code, "lat": 0, "lng": 0}, callback=True)["ok"]  # too late

    over = wait_for([ga], "game_over", keep=[], timeout=10)
    standings = over["standings"]
    assert standings[0]["placement"] == 1 and standings[0]["total_score"] > standings[1]["total_score"]
    assert games.find_by_code(code)["status"] == "finished"

    # reconnecting after the end redirects to the results
    late = sock(app, ca)
    late.emit("join_game", {"code": code})
    assert wait_for(late, "game_state")["status"] == "finished"
    assert ca.get(f"/game/{code}").status_code == 302

    # ── Sprint 2 reports now have data ──────────────────────
    winner_client = ca if standings[0]["user_id"] == games.find_by_code(code)["host_id"] else cb
    page = winner_client.get("/dashboard").data
    assert b"Games played" in page and b"No finished games yet" not in page
    assert code.encode() in winner_client.get("/history").data
    detail = winner_client.get(f"/history/{code}")
    assert detail.status_code == 200 and b"Round 1" in detail.data and b"Round 2" in detail.data

    data = winner_client.get("/analytics/data").get_json()
    assert data["timeline"]["labels"] == [f"#{code}"]
    assert sum(data["distribution"]["counts"]) == 2
    assert data["timeline"]["scores"][0] == standings[0]["total_score"]

    # only participants can open a game's breakdown
    stranger, _ = make_user("Stranger")
    assert stranger.get(f"/history/{code}").status_code == 404

    from app.models.statsmodels import StatsModel
    uid = standings[0]["user_id"]
    overview = StatsModel().overview(uid)
    assert overview["games_played"] == 1 and overview["wins"] == 1 and overview["win_rate"] == 100
    assert overview["best_round_score"] >= 4900 and overview["rounds_guessed"] >= 1


def test_public_match_autostarts_when_all_ready(app, make_user):
    db = Database()     # other tests may have left public lobbies open; start clean
    db.execute("UPDATE games SET status = 'abandoned' WHERE mode = 'public' AND status = 'waiting'")
    db.close()
    a, _ = make_user("AutoA")
    b, _ = make_user("AutoB")
    code = re.search(r"/lobby/([A-Z0-9]{6})", a.post("/play/matchmaking").headers["Location"]).group(1)
    b.post("/play/matchmaking")
    sa, sb = sock(app, a), sock(app, b)
    sa.emit("join_lobby", {"code": code}); sb.emit("join_lobby", {"code": code})
    assert games.find_by_code(code)["status"] == "waiting"           # B not ready yet
    sb.emit("set_ready", {"code": code, "ready": True})
    wait_for(sa, "game_started")
    assert games.find_by_code(code)["status"] == "playing"
    time.sleep(0.1)


def test_game_state_for_reconnecting_player(app, make_user):
    code, (ca, cb), (sa, sb) = make_lobby(make_user, app, name="Recon")
    sa.emit("update_settings", {"code": code, "rounds": 2, "time_limit": 30, "max_players": 4})
    sb.emit("set_ready", {"code": code, "ready": True})
    sa.emit("start_game", {"code": code})
    ga = sock(app, ca)
    ga.emit("join_game", {"code": code})
    first = wait_for(ga, "game_state")
    assert first["status"] == "playing" and first["round"] is None or first["round"]["number"] == 1
    r1 = wait_for(ga, "round_start") if first["round"] is None else first["round"]
    ga.emit("submit_guess", {"code": code, "lat": 10.0, "lng": 10.0})

    again = sock(app, ca)                       # refresh the page mid-round
    again.emit("join_game", {"code": code})
    state = wait_for(again, "game_state")
    assert state["round"]["number"] == 1 and state["my_guess"] == {"lat": 10.0, "lng": 10.0}
    assert len(state["guessed"]) == 1 and state["result"] is None


def test_admin_locations(make_client, make_user):
    admin = make_client()
    assert admin.post("/login", data={"email": "admin@gmail.com", "password": "admin123"}).status_code == 302
    assert b"Paris" in admin.get("/admin/locations").data
    assert b"Added" in admin.post("/admin/locations/add", data={
        "name": "Pokhara", "country": "Nepal", "lat": "28.2096", "lng": "83.9856"}, follow_redirects=True).data
    assert b"already exists" in admin.post("/admin/locations/add", data={
        "name": "Pokhara", "country": "Nepal", "lat": "1", "lng": "1"}, follow_redirects=True).data
    assert b"Latitude must" in admin.post("/admin/locations/add", data={
        "name": "Nowhere", "country": "X", "lat": "100", "lng": "0"}, follow_redirects=True).data

    normal, _ = make_user("NotAdmin")
    assert normal.get("/admin/locations").status_code == 302
    assert normal.post("/admin/locations/add", data={"name": "x", "country": "y", "lat": 1, "lng": 1}).status_code == 302
