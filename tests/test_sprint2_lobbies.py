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
