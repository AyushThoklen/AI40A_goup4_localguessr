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
