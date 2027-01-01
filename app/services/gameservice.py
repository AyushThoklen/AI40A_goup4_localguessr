
import logging
import math
import threading
from concurrent.futures import ThreadPoolExecutor
import time

import config
from app.extensions import socketio
from app.models.gamemodels import Game, Round, Guess
from app.services.mapillaryservice import mapillary_service
from app.utils.geo import haversine_km, score_for_distance

log = logging.getLogger(__name__)

_round_lock = threading.RLock()
_running_lock = threading.Lock()
_running_game_ids = set()

_preparing_lock = threading.Lock()
_preparing_game_ids = set()


def rank_players(players):
    """Add a placement to each player. Ties share a place."""
    ordered = sorted(players, key=lambda p: -p["total_score"])
    rank, previous = 0, None

    for position, player in enumerate(ordered, 1):
        if player["total_score"] != previous:
            rank, previous = position, player["total_score"]
        player["placement"] = rank

    return ordered


class GameService:
    """Runs a match using random worldwide Mapillary panoramas."""

    def __init__(self):
        self.game_model = Game()
        self.round_model = Round()
        self.guess_model = Guess()

    # ── Starting and recovery ───────────────────────────────

    def is_preparing(self, game_id):
        """Check whether a game's panoramas are being prepared."""
        with _preparing_lock:
            return game_id in _preparing_game_ids

    def start(self, game):
        """Start panorama preparation in the background."""

        game_id = game["id"]
        code = game["code"]

        with _preparing_lock:
            if game_id in _preparing_game_ids:
                return False, "This game is already preparing."

            current = self.game_model.find_by_id(game_id)
            if not current or current["status"] != "waiting":
                return False, "This game has already started."

            _preparing_game_ids.add(game_id)

        socketio.emit("game_preparing", {"code": code}, to=code)

        try:
            socketio.start_background_task(
                self._prepare_and_start_guarded,
                game_id,
                code,
            )
        except Exception:
            with _preparing_lock:
                _preparing_game_ids.discard(game_id)
            log.exception("Could not launch preparation for game %s.", code)
            socketio.emit(
                "game_preparation_failed",
                {"message": "Could not start game preparation. Please try again."},
                to=code,
            )
            return False, "Could not start game preparation."

        return True, ""

    def _prepare_and_start_guarded(self, game_id, code):
        """Prepare panoramas and start the game, reporting failures safely."""
        try:
            self._prepare_and_start(game_id, code)
        except Exception:
            log.exception("Panorama preparation failed for game %s.", code)
            socketio.emit(
                "game_preparation_failed",
                {"message": "Game preparation failed. Please try again."},
                to=code,
            )
        finally:
            with _preparing_lock:
                _preparing_game_ids.discard(game_id)

    def _prepare_and_start(self, game_id, code):
        """Find all unique real panoramas before creating any rounds."""

        game = self.game_model.find_by_id(game_id)
        if not game or game["status"] != "waiting":
            return

        rounds_total = game["rounds_total"]
        excluded_ids = self.round_model.recent_panorama_ids()
        locations = []

        log.info(
            "Preparing %s random panoramas for game %s.",
            rounds_total,
            code,
        )

        reservation_lock = threading.Lock()

        def find_unique_panorama(_):
            for _retry in range(3):
                with reservation_lock:
                    current_excluded = set(excluded_ids)

                panorama = mapillary_service.find_random_panorama(
                    excluded_ids=current_excluded,
                    attempts=8,
                )

                if not panorama:
                    log.warning(
                        "Panorama search failed; retrying for game %s.",
                        code,
                    )
                    continue

                with reservation_lock:
                    image_id = panorama["image_id"]
                    if image_id not in excluded_ids:
                        excluded_ids.add(image_id)
                        return panorama

            return None

        worker_count = min(3, rounds_total)

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            panoramas = list(
                executor.map(find_unique_panorama, range(rounds_total))
            )

        successful = [p for p in panoramas if p is not None]

        if len(successful) != rounds_total:
            log.warning(
                "Could only prepare %s of %s panoramas for game %s.",
                len(successful),
                rounds_total,
                code,
            )
            socketio.emit(
                "game_preparation_failed",
                {
                    "message": (
                        f"Could not find enough unused 360 panoramas. "
                        f"Found {len(successful)} of {rounds_total}. "
                        f"Please try again."
                    )
                },
                to=code,
            )
            return

        for number, panorama in enumerate(panoramas, 1):
            locations.append({
                "name": panorama["name"],
                "country": panorama["country"],
                "lat": panorama["lat"],
                "lng": panorama["lng"],
                "image_id": panorama["image_id"],
            })

            log.info(
                "Prepared round %s: %s, %s.",
                number,
                panorama["name"],
                panorama["country"],
            )

        if self.game_model.begin(game_id, len(locations)) == 0:
            socketio.emit(
                "game_preparation_failed",
                {"message": "This game could not be started. Please return to the lobby."},
                to=code,
            )
            return

        for number, location in enumerate(locations, 1):
            round_id = self.round_model.create(game_id, number, location)
            self.round_model.set_streetview(
                round_id,
                location["image_id"],
                location["lat"],
                location["lng"],
            )

        socketio.emit("game_started", {"code": code}, to=code)
        self._launch_game(game_id, code)

    def resume_active_games(self):
        """Resume games that were playing when the server stopped."""

        for game in self.game_model.playing_games():
            log.info("Recovering interrupted game %s.", game["code"])
            self._launch_game(game["id"], game["code"])

    def _launch_game(self, game_id, code):
        """Start only one background task per game in this process."""

        with _running_lock:
            if game_id in _running_game_ids:
                return

            _running_game_ids.add(game_id)

        socketio.start_background_task(
            self._run_game_guarded,
            game_id,
            code,
        )

    def _run_game_guarded(self, game_id, code):
        try:
            self._run_game(game_id, code)
        finally:
            with _running_lock:
                _running_game_ids.discard(game_id)

    # ── The game loop ───────────────────────────────────────

    def _run_game(self, game_id, code):
        try:
            socketio.sleep(config.GAME_START_DELAY)

            for rnd in self.round_model.for_game(game_id):

                if rnd["ended"]:
                    continue

                if self.game_model.player_count(game_id) == 0:
                    self.game_model.abandon(game_id)
                    return

                game = self.game_model.find_by_id(game_id)

                if not game or game["status"] != "playing":
                    return

                # IMPORTANT: use the refreshed round data.
                rnd = self._begin_round(game, rnd)

                self._wait_for_round(game, rnd)

                socketio.sleep(config.ROUND_RESULT_DELAY)

            game = self.game_model.find_by_id(game_id)

            if game and game["status"] == "playing":
                self._finish(game_id, code)

        except Exception:
            log.exception("Game %s crashed", code)

            self.game_model.abandon(game_id)

            socketio.emit(
                "game_aborted",
                {"message": "The game ended unexpectedly."},
                to=code,
            )

    def _begin_round(self, game, rnd):
        """Start a new round or restore an already-started round."""

        if not rnd["started_at"]:
            self.round_model.start(rnd["id"], time.time())

        rnd = self.round_model.find_by_id(rnd["id"])

        socketio.emit(
            "round_start",
            self._round_payload(game, rnd),
            to=game["code"],
        )

        # Return refreshed data containing started_at.
        return rnd

    def _wait_for_round(self, game, rnd):
        """Respect the original timer, including after a server restart."""

        deadline = (
            rnd["started_at"]
            + game["time_limit"]
            + config.GUESS_GRACE_SECONDS
        )

        while time.time() < deadline:
            current = self.round_model.find_by_id(rnd["id"])

            if not current or current["ended"]:
                return

            socketio.sleep(0.4)

        self.end_round(game["id"], rnd["id"])

    def _finish(self, game_id, code):
        self.game_model.finish(game_id)

        socketio.emit(
            "game_over",
            {
                "code": code,
                "standings": self._standings(game_id),
            },
            to=code,
        )

    # ── Guessing ────────────────────────────────────────────

    def submit_guess(self, code, user_id, lat, lng):
        """Score and store a player's guess."""

        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            return False, "Invalid position."

        if not (
            math.isfinite(lat)
            and math.isfinite(lng)
            and -90 <= lat <= 90
            and -180 <= lng <= 180
        ):
            return False, "Invalid position."

        game = self.game_model.find_by_code(code)

        if (
            not game
            or game["status"] != "playing"
            or not self.game_model.has_player(game["id"], user_id)
        ):
            return False, "You are not in a running game."

        with _round_lock:
            rnd = self.round_model.current(game["id"])

            if not rnd or rnd["ended"]:
                return False, "This round is over."

            if (
                time.time()
                > rnd["started_at"]
                + game["time_limit"]
                + config.GUESS_GRACE_SECONDS
            ):
                return False, "Time is up."

            if self.guess_model.exists(rnd["id"], user_id):
                return False, "You already guessed this round."

            distance = haversine_km(
                lat,
                lng,
                rnd["loc_lat"],
                rnd["loc_lng"],
            )

            self.guess_model.create(
                game["id"],
                rnd["id"],
                user_id,
                lat,
                lng,
                round(distance, 3),
                score_for_distance(distance),
            )

            guessed = len(self._guessed_ids(rnd["id"]))
            total = self.game_model.player_count(game["id"])

        socketio.emit(
            "player_guessed",
            {
                "user_id": user_id,
                "count": guessed,
                "total": total,
            },
            to=code,
        )

        if guessed >= total:
            self.end_round(game["id"], rnd["id"])

        return True, ""

    def end_round(self, game_id, round_id):
        """Close a round once and record misses."""

        with _round_lock:
            if self.round_model.mark_ended(round_id) == 0:
                return

            for player in self.game_model.players(game_id):
                if not self.guess_model.exists(
                    round_id,
                    player["user_id"],
                ):
                    self.guess_model.create_miss(
                        game_id,
                        round_id,
                        player["user_id"],
                    )

            self.game_model.update_totals(game_id)

        game = self.game_model.find_by_id(game_id)
        rnd = self.round_model.find_by_id(round_id)

        socketio.emit(
            "round_result",
            self.result_payload(game, rnd),
            to=game["code"],
        )

    # ── Payloads ────────────────────────────────────────────

    def _guessed_ids(self, round_id):
        return [
            guess["user_id"]
            for guess in self.guess_model.for_round(round_id)
        ]

    def _round_payload(self, game, rnd, started=None):
        started = started or rnd["started_at"]

        return {
            "number": rnd["round_number"],
            "total": game["rounds_total"],
            "lat": rnd["loc_lat"],
            "lng": rnd["loc_lng"],
            "time_limit": game["time_limit"],
            "ends_at": started + game["time_limit"],
            "server_now": time.time(),
            "pano": (
                rnd["pano_id"]
                if rnd["use_streetview"]
                else None
            ),
            "allow_move": config.STREETVIEW_ALLOW_MOVEMENT,
        }

    def _scoreboard(self, game_id):
        players = [
            {
                "user_id": player["user_id"],
                "name": player["name"],
                "emoji": player["avatar_emoji"],
                "color": player["avatar_color"],
                "total_score": player["total_score"],
            }
            for player in self.game_model.players(game_id)
        ]

        return rank_players(players)

    def _standings(self, game_id):
        return self._scoreboard(game_id)

    def result_payload(self, game, rnd):
        results = [
            {
                "user_id": guess["user_id"],
                "name": guess["name"],
                "emoji": guess["avatar_emoji"],
                "color": guess["avatar_color"],
                "lat": guess["lat"],
                "lng": guess["lng"],
                "distance_km": (
                    round(guess["distance_km"], 1)
                    if guess["distance_km"] is not None
                    else None
                ),
                "score": guess["score"],
            }
            for guess in self.guess_model.for_round(rnd["id"])
        ]

        return {
            "round_number": rnd["round_number"],
            "total_rounds": game["rounds_total"],
            "is_last": (
                rnd["round_number"] >= game["rounds_total"]
            ),
            "answer": {
                "lat": rnd["loc_lat"],
                "lng": rnd["loc_lng"],
                "name": rnd["loc_name"],
                "country": rnd["loc_country"],
            },
            "results": results,
            "scoreboard": self._scoreboard(game["id"]),
            "next_in": config.ROUND_RESULT_DELAY,
        }

    def state_for(self, game, user_id):
        """Return everything a reconnecting client needs."""

        state = {
            "status": game["status"],
            "code": game["code"],
            "scoreboard": self._scoreboard(game["id"]),
            "round": None,
            "guessed": [],
            "my_guess": None,
            "result": None,
        }

        rnd = self.round_model.current(game["id"])

        if game["status"] == "playing" and rnd:
            state["round"] = self._round_payload(game, rnd)
            state["guessed"] = self._guessed_ids(rnd["id"])

            mine = self.guess_model.user_for_round(
                rnd["id"],
                user_id,
            )

            if mine and mine["lat"] is not None:
                state["my_guess"] = {
                    "lat": mine["lat"],
                    "lng": mine["lng"],
                }

            if rnd["ended"]:
                state["result"] = self.result_payload(game, rnd)

        return state


game_service = GameService()
#panaramas are prepared in the background and the game is launched in a separate thread