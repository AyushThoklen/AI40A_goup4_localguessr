from app.models.database import Database

GAME_LIST_SQL = (
    "SELECT g.id, g.code, g.mode, g.rounds_total, g.ended_at, gp.total_score, "
    "(SELECT COUNT(*) FROM game_players p WHERE p.game_id = g.id) AS player_count, "
    "(SELECT COUNT(*) FROM game_players p WHERE p.game_id = g.id "
    " AND p.total_score > gp.total_score) + 1 AS placement "
    "FROM game_players gp JOIN games g ON g.id = gp.game_id "
    "WHERE gp.user_id = %s AND g.status = 'finished' "
)


def _num(value, digits=1):
    """DB aggregates can come back as Decimal/None: make them plain numbers."""
    return round(float(value), digits) if value is not None else None


class StatsModel:
    """Read-only reports over finished games (Sprint 2: overview, history, analytics)."""

    # ── Match history ───────────────────────────────────────

    def history(self, user_id, limit=10, offset=0):
        db = Database()
        rows = db.fetch_all(
            GAME_LIST_SQL + "ORDER BY g.ended_at DESC, g.id DESC LIMIT %s OFFSET %s",
            (user_id, limit, offset),
        )
        db.close()
        return rows

    def history_count(self, user_id):
        db = Database()
        row = db.fetch_one(
            "SELECT COUNT(*) AS total FROM game_players gp "
            "JOIN games g ON g.id = gp.game_id "
            "WHERE gp.user_id = %s AND g.status = 'finished'",
            (user_id,),
        )
        db.close()
        return row["total"]