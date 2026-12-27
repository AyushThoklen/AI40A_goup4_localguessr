import logging
import math
import threading
import time

import config
from app.extensions import socketio
from app.models.gamemodels import Game, Round, Guess
from app.models.locationmodels import Location
from app.services.streetviewservice import streetview_service
from app.utils.geo import haversine_km, score_for_distance

log = logging.getLogger(__name__)

# Guards "submit a guess" against "end the round" so a late guess cannot slip
# in between the moment misses are recorded and the totals are calculated.
_round_lock = threading.RLock()


def rank_players(players):
    """Add a 'placement' to each player (ties share a place). Best first."""
    ordered = sorted(players, key=lambda p: -p["total_score"])
    rank, previous = 0, None
    for position, player in enumerate(ordered, 1):
        if player["total_score"] != previous:
            rank, previous = position, player["total_score"]
        player["placement"] = rank
    return ordered


class GameService:
    """Runs a match: picks locations, times rounds, scores guesses, tells clients."""

    def __init__(self):
        self.game_model = Game()
        self.round_model = Round()
        self.guess_model = Guess()
        self.location_model = Location()

    # ── Starting ────────────────────────────────────────────

    def start(self, game):
        """Move a waiting lobby into play. Returns (ok, error_message)."""
        locations = self.location_model.random_locations(game["rounds_total"])
        if not locations:
            return False, "There are no locations yet. Ask an admin to add some."
        if self.game_model.begin(game["id"], len(locations)) == 0:
            return False, "This game has already started."
        for number, location in enumerate(locations, 1):
            self.round_model.create(game["id"], number, location)

        socketio.emit("game_started", {"code": game["code"]}, to=game["code"])
        socketio.start_background_task(self._run_game, game["id"], game["code"])
        return True, ""

    # ── The game loop (one background task per game) ────────

    def _run_game(self, game_id, code):
        try:
            socketio.sleep(config.GAME_START_DELAY)
            for rnd in self.round_model.for_game(game_id):
                if self.game_model.player_count(game_id) == 0:
                    self.game_model.abandon(game_id)
                    return
                game = self.game_model.find_by_id(game_id)
                self._begin_round(game, rnd)
                self._wait_for_round(game, rnd)
                socketio.sleep(config.ROUND_RESULT_DELAY)
            self._finish(game_id, code)
        except Exception:
            log.exception("Game %s crashed", code)
            self.game_model.abandon(game_id)
            socketio.emit("game_aborted", {"message": "The game ended unexpectedly."}, to=code)

    def _begin_round(self, game, rnd):
        # Pick the Street View panorama (free lookup + budget check) BEFORE the
        # clock starts, so network delay never eats into the players' time.
        panorama = streetview_service.plan_round(
            rnd["loc_lat"], rnd["loc_lng"], self.game_model.player_count(game["id"]))
        if panorama:
            self.round_model.set_streetview(
                rnd["id"], panorama["pano_id"], panorama["lat"], panorama["lng"])
            rnd = self.round_model.find_by_id(rnd["id"])

        started = time.time()
        self.round_model.start(rnd["id"], started)
        socketio.emit("round_start", self._round_payload(game, rnd, started), to=game["code"])

    def _wait_for_round(self, game, rnd):
        deadline = time.time() + game["time_limit"] + config.GUESS_GRACE_SECONDS
        while time.time() < deadline:
            if self.round_model.find_by_id(rnd["id"])["ended"]:
                return
            socketio.sleep(0.4)
        self.end_round(game["id"], rnd["id"])

    def _finish(self, game_id, code):
        self.game_model.finish(game_id)
        socketio.emit("game_over", {"code": code, "standings": self._standings(game_id)}, to=code)

    # ── Guessing ────────────────────────────────────────────

    def submit_guess(self, code, user_id, lat, lng):
        """Score and store a guess. Returns (ok, error_message)."""
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            return False, "Invalid position."
        if not (math.isfinite(lat) and math.isfinite(lng)
                and -90 <= lat <= 90 and -180 <= lng <= 180):
            return False, "Invalid position."

        game = self.game_model.find_by_code(code)
        if not game or game["status"] != "playing" or not self.game_model.has_player(game["id"], user_id):
            return False, "You are not in a running game."

        with _round_lock:
            rnd = self.round_model.current(game["id"])
            if not rnd or rnd["ended"]:
                return False, "This round is over."
            if time.time() > rnd["started_at"] + game["time_limit"] + config.GUESS_GRACE_SECONDS:
                return False, "Time is up."
            if self.guess_model.exists(rnd["id"], user_id):
                return False, "You already guessed this round."

            distance = haversine_km(lat, lng, rnd["loc_lat"], rnd["loc_lng"])
            self.guess_model.create(game["id"], rnd["id"], user_id, lat, lng,
                                    round(distance, 3), score_for_distance(distance))
            guessed = len(self._guessed_ids(rnd["id"]))
            total = self.game_model.player_count(game["id"])

        socketio.emit("player_guessed",
                      {"user_id": user_id, "count": guessed, "total": total}, to=code)
        if guessed >= total:
            self.end_round(game["id"], rnd["id"])
        return True, ""

    def end_round(self, game_id, round_id):
        """Close a round once: record misses, update totals, send the results."""
        with _round_lock:
            if self.round_model.mark_ended(round_id) == 0:
                return
            for player in self.game_model.players(game_id):
                if not self.guess_model.exists(round_id, player["user_id"]):
                    self.guess_model.create_miss(game_id, round_id, player["user_id"])
            self.game_model.update_totals(game_id)

        game = self.game_model.find_by_id(game_id)
        rnd = self.round_model.find_by_id(round_id)
        socketio.emit("round_result", self.result_payload(game, rnd), to=game["code"])

    # ── Payloads ────────────────────────────────────────────

    def _guessed_ids(self, round_id):
        return [g["user_id"] for g in self.guess_model.for_round(round_id)]

    def _round_payload(self, game, rnd, started=None):
        started = started or rnd["started_at"]
        return {
            "number": rnd["round_number"], "total": game["rounds_total"],
            "lat": rnd["loc_lat"], "lng": rnd["loc_lng"],
            "time_limit": game["time_limit"],
            "ends_at": started + game["time_limit"],
            "server_now": time.time(),
            # Street View only when this round was approved against the budget.
            "pano": rnd["pano_id"] if rnd["use_streetview"] else None,
            "allow_move": config.STREETVIEW_ALLOW_MOVEMENT,
        }

    def _scoreboard(self, game_id):
        players = [{"user_id": p["user_id"], "name": p["name"], "emoji": p["avatar_emoji"],
                    "color": p["avatar_color"], "total_score": p["total_score"]}
                   for p in self.game_model.players(game_id)]
        return rank_players(players)

    def _standings(self, game_id):
        return self._scoreboard(game_id)

    def result_payload(self, game, rnd):
        results = [{
            "user_id": g["user_id"], "name": g["name"], "emoji": g["avatar_emoji"],
            "color": g["avatar_color"], "lat": g["lat"], "lng": g["lng"],
            "distance_km": round(g["distance_km"], 1) if g["distance_km"] is not None else None,
            "score": g["score"],
        } for g in self.guess_model.for_round(rnd["id"])]
        return {
            "round_number": rnd["round_number"], "total_rounds": game["rounds_total"],
            "is_last": rnd["round_number"] >= game["rounds_total"],
            "answer": {"lat": rnd["loc_lat"], "lng": rnd["loc_lng"],
                       "name": rnd["loc_name"], "country": rnd["loc_country"]},
            "results": results, "scoreboard": self._scoreboard(game["id"]),
            "next_in": config.ROUND_RESULT_DELAY,
        }

    def state_for(self, game, user_id):
        """Everything a (re)connecting client needs to draw the game right now."""
        state = {"status": game["status"], "code": game["code"],
                 "scoreboard": self._scoreboard(game["id"]),
                 "round": None, "guessed": [], "my_guess": None, "result": None}
        rnd = self.round_model.current(game["id"])
        if game["status"] == "playing" and rnd:
            state["round"] = self._round_payload(game, rnd)
            state["guessed"] = self._guessed_ids(rnd["id"])
            mine = self.guess_model.user_for_round(rnd["id"], user_id)
            if mine and mine["lat"] is not None:
                state["my_guess"] = {"lat": mine["lat"], "lng": mine["lng"]}
            if rnd["ended"]:
                state["result"] = self.result_payload(game, rnd)
        return state


game_service = GameService()
