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

    # ── Performance overview ────────────────────────────────

    def overview(self, user_id):
        db = Database()
        games = db.fetch_all(GAME_LIST_SQL + "ORDER BY g.ended_at, g.id", (user_id,))
        guess = db.fetch_one(
            "SELECT COUNT(*) AS rounds, AVG(gu.distance_km) AS avg_distance, "
            "MIN(gu.distance_km) AS best_distance, MAX(gu.score) AS best_round, "
            "AVG(gu.score) AS avg_round, "
            "SUM(CASE WHEN gu.score >= 4900 THEN 1 ELSE 0 END) AS near_perfect "
            "FROM guesses gu JOIN games g ON g.id = gu.game_id "
            "WHERE gu.user_id = %s AND g.status = 'finished' AND gu.lat IS NOT NULL",
            (user_id,),
        )
        db.close()

        multiplayer = [g for g in games if g["player_count"] > 1]
        wins = sum(1 for g in multiplayer if g["placement"] == 1)
        scores = [g["total_score"] for g in games]
        return {
            "games_played": len(games),
            "multiplayer_games": len(multiplayer),
            "wins": wins,
            "win_rate": round(100 * wins / len(multiplayer)) if multiplayer else None,
            "avg_game_score": round(sum(scores) / len(scores)) if scores else None,
            "best_game_score": max(scores) if scores else None,
            "rounds_guessed": guess["rounds"] or 0,
            "avg_round_score": _num(guess["avg_round"], 0),
            "best_round_score": guess["best_round"],
            "avg_distance_km": _num(guess["avg_distance"]),
            "best_distance_km": _num(guess["best_distance"], 2),
            "near_perfect_rounds": int(guess["near_perfect"] or 0),
        }

    # ── Analytics graphs ────────────────────────────────────

    def analytics(self, user_id):
        db = Database()
        games = db.fetch_all(GAME_LIST_SQL + "ORDER BY g.ended_at DESC, g.id DESC LIMIT 20",
                             (user_id,))
        games.reverse()  # oldest -> newest for a left-to-right timeline

        distances = {
            row["game_id"]: row["d"]
            for row in db.fetch_all(
                "SELECT game_id, AVG(distance_km) AS d FROM guesses "
                "WHERE user_id = %s AND distance_km IS NOT NULL GROUP BY game_id",
                (user_id,),
            )
        }
        round_scores = [
            row["score"] for row in db.fetch_all(
                "SELECT gu.score FROM guesses gu JOIN games g ON g.id = gu.game_id "
                "WHERE gu.user_id = %s AND g.status = 'finished'",
                (user_id,),
            )
        ]
        countries = db.fetch_all(
            "SELECT gr.loc_country AS country, COUNT(*) AS rounds, AVG(gu.score) AS avg_score "
            "FROM guesses gu JOIN game_rounds gr ON gr.id = gu.round_id "
            "JOIN games g ON g.id = gu.game_id "
            "WHERE gu.user_id = %s AND g.status = 'finished' "
            "GROUP BY gr.loc_country ORDER BY avg_score DESC LIMIT 10",
            (user_id,),
        )
        db.close()

        buckets = ["0-999", "1000-1999", "2000-2999", "3000-3999", "4000-5000"]
        counts = [0] * 5
        for score in round_scores:
            counts[min(score // 1000, 4)] += 1

        return {
            "timeline": {
                "labels": [f"#{g['code']}" for g in games],
                "scores": [g["total_score"] for g in games],
                "avg_distance": [_num(distances.get(g["id"])) for g in games],
            },
            "distribution": {"labels": buckets, "counts": counts},
            "countries": {
                "labels": [c["country"] for c in countries],
                "scores": [_num(c["avg_score"], 0) for c in countries],
                "rounds": [c["rounds"] for c in countries],
            },
        }
# 12334
