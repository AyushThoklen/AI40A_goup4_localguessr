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

    def game_detail(self, code, user_id):
        """Full breakdown of one finished game, only for people who played it."""
        db = Database()
        game = db.fetch_one(
            "SELECT g.* FROM games g JOIN game_players gp ON gp.game_id = g.id "
            "WHERE g.code = %s AND gp.user_id = %s AND g.status = 'finished'",
            (code, user_id),
        )
        if not game:
            db.close()
            return None

        standings = db.fetch_all(
            "SELECT gp.user_id, gp.total_score, u.name, u.avatar_emoji, u.avatar_color "
            "FROM game_players gp JOIN users u ON u.id = gp.user_id "
            "WHERE gp.game_id = %s ORDER BY gp.total_score DESC, gp.id",
            (game["id"],),
        )
        rows = db.fetch_all(
            "SELECT gr.round_number, gr.loc_name, gr.loc_country, gr.loc_lat, gr.loc_lng, "
            "gu.user_id, u.name, gu.lat, gu.lng, gu.distance_km, gu.score "
            "FROM game_rounds gr "
            "LEFT JOIN guesses gu ON gu.round_id = gr.id "
            "LEFT JOIN users u ON u.id = gu.user_id "
            "WHERE gr.game_id = %s AND gr.ended = 1 "
            "ORDER BY gr.round_number, gu.score DESC",
            (game["id"],),
        )
        db.close()

        rank = 0
        previous = None
        for position, entry in enumerate(standings, 1):
            if entry["total_score"] != previous:
                rank = position
                previous = entry["total_score"]
            entry["placement"] = rank

        rounds = {}
        for row in rows:
            rnd = rounds.setdefault(row["round_number"], {
                "number": row["round_number"], "name": row["loc_name"],
                "country": row["loc_country"], "lat": row["loc_lat"],
                "lng": row["loc_lng"], "guesses": [],
            })
            if row["user_id"] is not None:
                rnd["guesses"].append({
                    "user_id": row["user_id"], "name": row["name"],
                    "lat": row["lat"], "lng": row["lng"],
                    "distance_km": _num(row["distance_km"]), "score": row["score"],
                })
        return {"game": game, "standings": standings, "rounds": list(rounds.values())}
