"""Street View free-tier guard. Google is stubbed: these tests never touch the network."""
import re
import time

import pytest
import requests

import config
from app.extensions import socketio
from app.models.database import Database
from app.models.gamemodels import Game, Round
from app.services.streetviewservice import StreetViewService

from test_sprint3_realtime import make_lobby, sock, wait_for

sv = StreetViewService()


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture()
def keys(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "browser-key")
    monkeypatch.setattr(config, "GOOGLE_SERVER_KEY", "server-key")
    db = Database()
    db.execute("DELETE FROM streetview_usage")
    db.close()


def stub_google(monkeypatch, payload, calls=None):
    def fake_get(url, params=None, timeout=None):
        if calls is not None:
            calls.append((url, params))
        return FakeResponse(payload)
    monkeypatch.setattr(requests, "get", fake_get)


OK = {"status": "OK", "pano_id": "PANO123", "location": {"lat": 48.86, "lng": 2.35}}


def test_disabled_without_both_keys(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "")
    monkeypatch.setattr(config, "GOOGLE_SERVER_KEY", "server-key")
    assert not sv.enabled()
    assert sv.plan_round(1, 1, 2) is None       # and it must not even try the network


def test_metadata_lookup_is_the_free_endpoint(keys, monkeypatch):
    calls = []
    stub_google(monkeypatch, OK, calls)
    pano = sv.find_panorama(48.85, 2.35)
    assert pano == {"pano_id": "PANO123", "lat": 48.86, "lng": 2.35}
    url, params = calls[0]
    assert url.endswith("/streetview/metadata")          # free, unmetered endpoint
    assert params["key"] == "server-key" and params["source"] == "outdoor"


def test_no_coverage_or_errors_fall_back_and_spend_nothing(keys, monkeypatch):
    for payload in ({"status": "ZERO_RESULTS"}, {"status": "REQUEST_DENIED", "error_message": "x"}):
        stub_google(monkeypatch, payload)
        assert sv.plan_round(0, 0, 3) is None
    assert sv.used_this_month() == 0                     # no coverage => no budget spent

    def boom(*a, **k):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(requests, "get", boom)
    assert sv.plan_round(0, 0, 3) is None


def test_budget_is_reserved_per_player_and_never_exceeded(keys, monkeypatch):
    monkeypatch.setattr(config, "STREETVIEW_MONTHLY_LIMIT", 5)
    monkeypatch.setattr(config, "STREETVIEW_ALLOW_MOVEMENT", False)
    stub_google(monkeypatch, OK)
    assert sv.plan_round(1, 1, 2)["pano_id"] == "PANO123"      # 2 used
    assert sv.plan_round(1, 1, 3)["pano_id"] == "PANO123"      # 5 used (exactly the limit)
    assert sv.used_this_month() == 5
    assert sv.plan_round(1, 1, 1) is None                      # would be 6 -> aerial instead
    assert sv.used_this_month() == 5                           # a refusal costs nothing


def test_movement_budgets_several_loads_per_player(keys, monkeypatch):
    monkeypatch.setattr(config, "STREETVIEW_MONTHLY_LIMIT", 100)
    monkeypatch.setattr(config, "STREETVIEW_ALLOW_MOVEMENT", True)
    monkeypatch.setattr(config, "STREETVIEW_LOADS_IF_MOVEMENT", 4)
    stub_google(monkeypatch, OK)
    sv.plan_round(1, 1, 3)
    assert sv.used_this_month() == 12


def test_usage_is_tracked_per_month(keys, monkeypatch):
    monkeypatch.setattr(config, "STREETVIEW_MONTHLY_LIMIT", 3)
    stub_google(monkeypatch, OK)
    sv.plan_round(1, 1, 3)
    assert sv.plan_round(1, 1, 1) is None                      # this month is full
    monkeypatch.setattr(StreetViewService, "month_key", staticmethod(lambda: "2099-01"))
    assert sv.plan_round(1, 1, 3) is not None                  # a new month starts at zero


def test_full_game_uses_panorama_then_aerial_when_budget_ends(app, make_user, keys, monkeypatch):
    # Budget for exactly one round of two players: round 1 Street View, round 2 aerial.
    monkeypatch.setattr(config, "STREETVIEW_MONTHLY_LIMIT", 2)
    monkeypatch.setattr(config, "STREETVIEW_ALLOW_MOVEMENT", False)
    stub_google(monkeypatch, OK)

    code, (ca, cb), (sa, sb) = make_lobby(make_user, app, name="Sv")
    assert sa.emit("update_settings", {"code": code, "rounds": 2, "time_limit": 3, "max_players": 4},
                   callback=True)["ok"]
    sb.emit("set_ready", {"code": code, "ready": True})
    assert sa.emit("start_game", {"code": code}, callback=True)["ok"]
    wait_for(sa, "game_started")

    ga = sock(app, ca)
    ga.emit("join_game", {"code": code})
    r1 = wait_for(ga, "round_start", keep=[])
    assert r1["pano"] == "PANO123" and r1["allow_move"] is False
    assert (r1["lat"], r1["lng"]) == (48.86, 2.35)             # answer = where the pano really is

    ga.emit("submit_guess", {"code": code, "lat": 48.86, "lng": 2.35})
    res = wait_for(ga, "round_result", keep=[], timeout=10)
    assert res["results"][0]["score"] == 5000                  # scored against the panorama's spot
    assert (res["answer"]["lat"], res["answer"]["lng"]) == (48.86, 2.35)

    r2 = wait_for(ga, "round_start", keep=[], timeout=10)
    assert r2["pano"] is None                                  # budget gone -> free aerial view
    wait_for(ga, "game_over", keep=[], timeout=12)
    assert sv.used_this_month() == 2

    # A reconnecting player gets the same payload and is NOT charged again.
    late = sock(app, ca)
    late.emit("join_game", {"code": code})
    assert sv.used_this_month() == 2


def test_round_state_for_reconnect_keeps_panorama(app, make_user, keys, monkeypatch):
    monkeypatch.setattr(config, "STREETVIEW_MONTHLY_LIMIT", 50)
    stub_google(monkeypatch, OK)
    code, (ca, cb), (sa, sb) = make_lobby(make_user, app, name="SvRe")
    sa.emit("update_settings", {"code": code, "rounds": 1, "time_limit": 30, "max_players": 4})
    sb.emit("set_ready", {"code": code, "ready": True})
    sa.emit("start_game", {"code": code})
    first = sock(app, ca)
    first.emit("join_game", {"code": code})
    wait_for(first, "round_start", keep=[])
    used = sv.used_this_month()

    again = sock(app, cb)
    again.emit("join_game", {"code": code})
    state = wait_for(again, "game_state")
    assert state["round"]["pano"] == "PANO123"
    assert sv.used_this_month() == used


def test_admin_page_shows_budget(make_client, keys):
    admin = make_client()
    admin.post("/login", data={"email": "admin@gmail.com", "password": "admin123"})
    page = admin.get("/admin/locations").data
    assert b"Street View budget" in page and b"panorama loads counted" in page
