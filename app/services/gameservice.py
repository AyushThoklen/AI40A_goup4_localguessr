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
