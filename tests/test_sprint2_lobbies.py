import re

import pytest

from app.models.gamemodels import Game
from app.utils.geo import haversine_km, score_for_distance

games = Game()


def _code_from(response):
    return re.search(r"/lobby/([A-Z0-9]{6})", response.headers["Location"]).group(1)


def create_private(client, rounds=3, time_limit=30, max_players=4):
    r = client.post("/play/create", data={"rounds": rounds, "time_limit": time_limit,
                                          "max_players": max_players})
    assert r.status_code == 302, r.data
    return _code_from(r)


def test_scoring_and_distance():
    assert score_for_distance(0) == 5000
    assert score_for_distance(0.01) == 5000
    assert score_for_distance(1500) < 2000 < score_for_distance(300)
    assert score_for_distance(20000) < 5
    # Paris -> London is roughly 344 km
    assert 335 < haversine_km(48.8566, 2.3522, 51.5074, -0.1278) < 350


def test_play_pages_require_login(make_client):
    c = make_client()
    for url in ("/play", "/dashboard", "/history", "/analytics", "/profile"):
        assert c.get(url).status_code == 302
    assert c.post("/play/matchmaking").status_code == 302


def test_private_lobby_create_join_leave(make_user):
    host, _ = make_user("Host")
    guest, _ = make_user("Guest")
    code = create_private(host)

    assert host.get(f"/lobby/{code}").status_code == 200
    assert guest.get(f"/lobby/{code}").status_code == 302         # not a member yet

    joined = guest.post("/play/join", data={"code": code.lower()})  # codes are case-insensitive
    assert joined.status_code == 302 and code in joined.headers["Location"]
    assert guest.get(f"/lobby/{code}").status_code == 200

    game = games.find_by_code(code)
    assert game["mode"] == "private" and games.player_count(game["id"]) == 2

    guest.post(f"/lobby/{code}/leave")
    assert games.player_count(game["id"]) == 1


def test_join_errors(make_user):
    host, _ = make_user("H2")
    guest, _ = make_user("G2")
    assert b"No lobby with that code" in guest.post("/play/join", data={"code": "ZZZZZZ"},
                                                      follow_redirects=True).data
    code = create_private(host, max_players=1)
    assert b"full" in guest.post("/play/join", data={"code": code}, follow_redirects=True).data


def test_create_validation(make_user):
    c, _ = make_user("Val")
    for bad in ({"rounds": 99, "time_limit": 30, "max_players": 4},
                {"rounds": 3, "time_limit": 0, "max_players": 4},
                {"rounds": 3, "time_limit": 30, "max_players": 50},
                {"rounds": "x", "time_limit": 30, "max_players": 4}):
        r = c.post("/play/create", data=bad, follow_redirects=True)
        assert b"/lobby/" not in r.request.path.encode()
        assert b"Rounds must" in r.data or b"Time limit" in r.data or b"Max players" in r.data \
            or b"whole numbers" in r.data


def test_one_active_game_per_user(make_user):
    c, _ = make_user("Solo")
    code = create_private(c)
    second = c.post("/play/create", data={"rounds": 3, "time_limit": 30, "max_players": 4})
    assert second.headers["Location"].endswith(f"/lobby/{code}")   # sent back to the first
    assert c.post("/play/matchmaking").headers["Location"].endswith(f"/lobby/{code}")


def test_host_leaving_transfers_host_and_empty_lobby_closes(make_user):
    host, _ = make_user("Boss")
    guest, _ = make_user("Deputy")
    code = create_private(host)
    guest.post("/play/join", data={"code": code})
    game = games.find_by_code(code)

    host.post(f"/lobby/{code}/leave")
    game = games.find_by_code(code)
    players = games.players(game["id"])
    assert len(players) == 1 and game["host_id"] == players[0]["user_id"]
    assert players[0]["is_ready"] == 1                              # new host counts as ready

    guest.post(f"/lobby/{code}/leave")
    assert games.find_by_code(code) is None


def test_public_matchmaking_pairs_players(make_user):
    a, _ = make_user("MatchA")
    b, _ = make_user("MatchB")
    c, _ = make_user("MatchC")
    code_a = _code_from(a.post("/play/matchmaking"))
    code_b = _code_from(b.post("/play/matchmaking"))
    assert code_a == code_b                                          # B joined A's open lobby
    game = games.find_by_code(code_a)
    assert game["mode"] == "public" and games.player_count(game["id"]) == 2

    # fill it up, the next player gets a brand-new lobby
    games.update_settings(game["id"], 3, 30, 2)
    code_c = _code_from(c.post("/play/matchmaking"))
    assert code_c != code_a


def test_private_lobbies_are_not_matchmade(make_user):
    host, _ = make_user("Priv")
    other, _ = make_user("Rando")
    code = create_private(host)
    assert _code_from(other.post("/play/matchmaking")) != code


def test_dashboard_history_analytics_empty_state(make_user):
    c, _ = make_user("Newbie")
    assert b"No finished games yet" in c.get("/dashboard").data
    assert b"have not finished a game" in c.get("/history").data
    data = c.get("/analytics/data").get_json()
    assert data["timeline"]["labels"] == [] and data["distribution"]["counts"] == [0] * 5
    assert c.get("/history/ABCDEF").status_code == 404
# 12