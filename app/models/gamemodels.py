import random
import time

from app.models.basemodels import BaseModel
from app.models.database import Database

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion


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

    def find_open_public(self, user_id):
        """Oldest public lobby that still has a free seat (public matchmaking)."""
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