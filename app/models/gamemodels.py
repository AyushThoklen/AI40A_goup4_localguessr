
import random
import time

from app.models.basemodels import BaseModel
from app.models.database import Database

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class Game(BaseModel):
    """A lobby / match. Status: waiting -> playing -> finished (or abandoned)."""

    @property
    def table(self):
        return "games"

    # ── Create / find ───────────────────────────────────────

    def generate_code(self):
        while True:
            code = "".join(random.choice(CODE_ALPHABET) for _ in range(6))
            if not self.find_by("code", code):
                return code

    def create(self, host_id, mode, rounds_total, time_limit, max_players):
        """Create a lobby and put the host in it. Returns (game_id, code)."""
        code = self.generate_code()
        db = Database()
        game_id = db.insert(
            "INSERT INTO games (code, host_id, mode, status, rounds_total, time_limit, max_players) "
            "VALUES (%s, %s, %s, 'waiting', %s, %s, %s)",
            (code, host_id, mode, rounds_total, time_limit, max_players),
        )
        db.insert(
            "INSERT INTO game_players (game_id, user_id, is_ready) VALUES (%s, %s, 1)",
            (game_id, host_id),
        )
        db.close()
        return game_id, code

    def find_by_code(self, code):
        return self.find_by("code", (code or "").strip().upper())

    def active_for_user(self, user_id):
        """The waiting/playing game a user is currently in (if any)."""
        db = Database()
        row = db.fetch_one(
            "SELECT g.* FROM games g JOIN game_players gp ON gp.game_id = g.id "
            "WHERE gp.user_id = %s AND g.status IN ('waiting', 'playing') "
            "ORDER BY g.id DESC LIMIT 1",
            (user_id,),
        )
        db.close()
        return row

    def playing_games(self):
        """Return games interrupted while their status was playing."""
        db = Database()
        rows = db.fetch_all(
            "SELECT * FROM games WHERE status = 'playing' ORDER BY id",
            (),
        )
        db.close()
        return rows

    def find_open_public(self, user_id):
        """Oldest public lobby that still has a free seat."""
        db = Database()
        row = db.fetch_one(
            "SELECT g.* FROM games g "
            "WHERE g.mode = 'public' AND g.status = 'waiting' "
            "AND (SELECT COUNT(*) FROM game_players gp WHERE gp.game_id = g.id) < g.max_players "
            "AND g.id NOT IN (SELECT game_id FROM game_players WHERE user_id = %s) "
            "ORDER BY g.id LIMIT 1",
            (user_id,),
        )
        db.close()
        return row

    # ── Players ─────────────────────────────────────────────

    def players(self, game_id):
        db = Database()
        rows = db.fetch_all(
            "SELECT gp.user_id, gp.is_ready, gp.total_score, "
            "u.name, u.avatar_emoji, u.avatar_color "
            "FROM game_players gp JOIN users u ON u.id = gp.user_id "
            "WHERE gp.game_id = %s ORDER BY gp.id",
            (game_id,),
        )
        db.close()
        return rows

    def player_count(self, game_id):
        db = Database()
        row = db.fetch_one(
            "SELECT COUNT(*) AS total FROM game_players WHERE game_id = %s",
            (game_id,),
        )
        db.close()
        return row["total"]

    def has_player(self, game_id, user_id):
        db = Database()
        row = db.fetch_one(
            "SELECT id FROM game_players WHERE game_id = %s AND user_id = %s",
            (game_id, user_id),
        )
        db.close()
        return row is not None

    def add_player(self, game_id, user_id):
        db = Database()
        db.insert(
            "INSERT INTO game_players (game_id, user_id, is_ready) VALUES (%s, %s, 0)",
            (game_id, user_id),
        )
        db.close()

    def remove_player(self, game_id, user_id):
        db = Database()
        db.execute(
            "DELETE FROM game_players WHERE game_id = %s AND user_id = %s",
            (game_id, user_id),
        )
        db.close()

    def set_ready(self, game_id, user_id, ready):
        db = Database()
        db.execute(
            "UPDATE game_players SET is_ready = %s WHERE game_id = %s AND user_id = %s",
            (1 if ready else 0, game_id, user_id),
        )
        db.close()

    def reset_ready(self, game_id, except_user_id):
        """Settings changed: everyone except the host must confirm again."""
        db = Database()
        db.execute(
            "UPDATE game_players SET is_ready = 0 WHERE game_id = %s AND user_id != %s",
            (game_id, except_user_id),
        )
        db.close()

    def set_host(self, game_id, user_id):
        db = Database()
        db.execute(
            "UPDATE games SET host_id = %s WHERE id = %s",
            (user_id, game_id),
        )
        db.execute(
            "UPDATE game_players SET is_ready = 1 WHERE game_id = %s AND user_id = %s",
            (game_id, user_id),
        )
        db.close()

    def update_totals(self, game_id):
        """Recalculate every player's total from their guesses."""
        db = Database()
        db.execute(
            "UPDATE game_players SET total_score = ("
            "SELECT COALESCE(SUM(score), 0) FROM guesses "
            "WHERE guesses.game_id = game_players.game_id "
            "AND guesses.user_id = game_players.user_id) "
            "WHERE game_id = %s",
            (game_id,),
        )
        db.close()

    # ── Settings & status ───────────────────────────────────

    def update_settings(self, game_id, rounds_total, time_limit, max_players):
        db = Database()
        db.execute(
            "UPDATE games SET rounds_total = %s, time_limit = %s, max_players = %s "
            "WHERE id = %s AND status = 'waiting'",
            (rounds_total, time_limit, max_players, game_id),
        )
        db.close()

    def begin(self, game_id, rounds_total):
        """Atomically switch waiting -> playing."""
        db = Database()
        changed = db.execute(
            "UPDATE games SET status = 'playing', rounds_total = %s, started_at = %s "
            "WHERE id = %s AND status = 'waiting'",
            (rounds_total, int(time.time()), game_id),
        )
        db.close()
        return changed

    def finish(self, game_id):
        db = Database()
        db.execute(
            "UPDATE games SET status = 'finished', ended_at = %s WHERE id = %s",
            (int(time.time()), game_id),
        )
        db.close()

    def abandon(self, game_id):
        db = Database()
        db.execute(
            "UPDATE games SET status = 'abandoned' WHERE id = %s",
            (game_id,),
        )
        db.close()


class Round(BaseModel):
    """One round of a game. The location is copied in so history never breaks."""

    @property
    def table(self):
        return "game_rounds"

    def create(self, game_id, number, location):
        db = Database()
        round_id = db.insert(
            "INSERT INTO game_rounds (game_id, round_number, loc_name, loc_country, loc_lat, loc_lng) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                game_id,
                number,
                location["name"],
                location["country"],
                location["lat"],
                location["lng"],
            ),
        )
        db.close()
        return round_id

    def for_game(self, game_id):
        db = Database()
        rows = db.fetch_all(
            "SELECT * FROM game_rounds WHERE game_id = %s ORDER BY round_number",
            (game_id,),
        )
        db.close()
        return rows

    def recent_panorama_ids(self, limit=500):
        """Return recently used panorama IDs to avoid repeating locations."""
        db = Database()
        rows = db.fetch_all(
            "SELECT pano_id FROM game_rounds "
            "WHERE pano_id IS NOT NULL "
            "ORDER BY id DESC LIMIT %s",
            (limit,),
        )
        db.close()
        return {row["pano_id"] for row in rows}

    def current(self, game_id):
        """The latest round that has been started."""
        db = Database()
        row = db.fetch_one(
            "SELECT * FROM game_rounds WHERE game_id = %s AND started_at IS NOT NULL "
            "ORDER BY round_number DESC LIMIT 1",
            (game_id,),
        )
        db.close()
        return row

    def start(self, round_id, timestamp):
        db = Database()
        db.execute(
            "UPDATE game_rounds SET started_at = %s WHERE id = %s AND started_at IS NULL",
            (timestamp, round_id),
        )
        db.close()

    def set_streetview(self, round_id, pano_id, lat, lng):
        """Pin the round to a real panorama; the answer becomes where it really is."""
        db = Database()
        db.execute(
            "UPDATE game_rounds SET pano_id = %s, use_streetview = 1, "
            "loc_lat = %s, loc_lng = %s WHERE id = %s",
            (pano_id, lat, lng, round_id),
        )
        db.close()

    def mark_ended(self, round_id):
        """Atomic: returns 1 only for the caller that actually ended the round."""
        db = Database()
        changed = db.execute(
            "UPDATE game_rounds SET ended = 1 WHERE id = %s AND ended = 0",
            (round_id,),
        )
        db.close()
        return changed


class Guess(BaseModel):
    """A player's answer for one round."""

    @property
    def table(self):
        return "guesses"

    def create(self, game_id, round_id, user_id, lat, lng, distance_km, score):
        db = Database()
        db.insert(
            "INSERT INTO guesses (game_id, round_id, user_id, lat, lng, distance_km, score) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (game_id, round_id, user_id, lat, lng, distance_km, score),
        )
        db.close()

    def create_miss(self, game_id, round_id, user_id):
        self.create(game_id, round_id, user_id, None, None, None, 0)

    def exists(self, round_id, user_id):
        db = Database()
        row = db.fetch_one(
            "SELECT id FROM guesses WHERE round_id = %s AND user_id = %s",
            (round_id, user_id),
        )
        db.close()
        return row is not None

    def for_round(self, round_id):
        db = Database()
        rows = db.fetch_all(
            "SELECT gu.user_id, gu.lat, gu.lng, gu.distance_km, gu.score, "
            "u.name, u.avatar_emoji, u.avatar_color "
            "FROM guesses gu JOIN users u ON u.id = gu.user_id "
            "WHERE gu.round_id = %s ORDER BY gu.score DESC, gu.id",
            (round_id,),
        )
        db.close()
        return rows

    def user_for_round(self, round_id, user_id):
        db = Database()
        row = db.fetch_one(
            "SELECT * FROM guesses WHERE round_id = %s AND user_id = %s",
            (round_id, user_id),
        )
        db.close()
        return row
