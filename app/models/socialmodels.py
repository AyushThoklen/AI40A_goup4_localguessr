"""Sprint 4/5 data: XP, achievements, leaderboard, friends, invites, reports, custom maps."""
import math
import random
from app.models.database import Database

def run(method, query, params=()):
    db = Database()
    try:
        return getattr(db, method)(query, params)
    finally:
        db.close()

SCORES = ("SELECT u.id, u.name, u.avatar_emoji, COUNT(DISTINCT g.id) AS games, "
          "COALESCE(SUM(gu.score),0) AS points, COALESCE(MAX(gu.score),0) AS best FROM users u "
          "JOIN guesses gu ON gu.user_id=u.id JOIN games g ON g.id=gu.game_id AND g.status='finished' ")

def level(points):
    xp = int(points) // 10
    n = int(math.sqrt(xp / 100)) + 1
    low, high = 100 * (n - 1) ** 2, 100 * n ** 2
    return {"xp": xp, "level": n, "next": high, "percent": int(100 * (xp - low) / (high - low))}

def achievements(s):
    rules = [("First match", "Finish a game", s["games"], 1),
             ("Regular", "Finish 10 games", s["games"], 10),
             ("Sharp eye", "Score 4,500 in one round", s["best"], 4500),
             ("Bullseye", "Score 4,990 in one round", s["best"], 4990),
             ("Globetrotter", "Earn 50,000 points", s["points"], 50000)]
    return [{"name": n, "how": h, "done": v >= t, "have": min(int(v), t), "goal": t} for n, h, v, t in rules]

def stats_for(user_id):
    return run("fetch_one", SCORES + "WHERE u.id=%s GROUP BY u.id, u.name, u.avatar_emoji", (user_id,)) \
        or {"games": 0, "points": 0, "best": 0}

def leaderboard():
    return run("fetch_all", SCORES + "WHERE u.id NOT IN (SELECT user_id FROM bans) "
               "GROUP BY u.id, u.name, u.avatar_emoji ORDER BY points DESC LIMIT 50")

def is_banned(user_id):
    return bool(run("fetch_one", "SELECT user_id FROM bans WHERE user_id=%s", (user_id,)))

def friendships(user_id):
    return run("fetch_all",
        "SELECT f.id, f.status, f.user_id AS sender, u.id AS other, u.name, u.avatar_emoji FROM friendships f "
        "JOIN users u ON u.id = CASE WHEN f.user_id=%s THEN f.friend_id ELSE f.user_id END "
        "WHERE f.user_id=%s OR f.friend_id=%s", (user_id,) * 3)

def are_friends(a, b):
    return any(f["other"] == b and f["status"] == "accepted" for f in friendships(a))

def pending_invites(user_id):
    return run("fetch_all",
        "SELECT i.id, g.code, u.name FROM invites i JOIN games g ON g.id=i.game_id AND g.status='waiting' "
        "JOIN users u ON u.id=i.from_id WHERE i.to_id=%s", (user_id,))

def maps_for(user_id):
    return run("fetch_all",
        "SELECT m.id, m.name, COUNT(l.id) AS places FROM custom_maps m "
        "LEFT JOIN custom_map_locations l ON l.map_id=m.id WHERE m.owner_id=%s "
        "GROUP BY m.id, m.name", (user_id,))

def map_locations_for_game(game_id, limit):
    rows = run("fetch_all",
        "SELECT l.name, l.country, l.lat, l.lng FROM custom_map_locations l "
        "JOIN game_maps gm ON gm.map_id=l.map_id WHERE gm.game_id=%s", (game_id,))
    return random.sample(list(rows), min(limit, len(rows)))
