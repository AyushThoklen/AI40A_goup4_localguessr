import config
from app.extensions import socketio
from app.models.gamemodels import Game


class LobbyService:
    """Lobby rules shared by the HTTP controllers and the socket handlers."""

    def __init__(self):
        self.game_model = Game()

    # ── State sent to every client in a lobby ───────────────

    def build_state(self, code):
        game = self.game_model.find_by_code(code)
        if not game:
            return None
        players = []
        for p in self.game_model.players(game["id"]):
            is_host = p["user_id"] == game["host_id"]
            players.append({
                "id": p["user_id"], "name": p["name"],
                "emoji": p["avatar_emoji"], "color": p["avatar_color"],
                "is_host": is_host, "ready": is_host or bool(p["is_ready"]),
            })
        return {
            "code": game["code"], "mode": game["mode"], "status": game["status"],
            "host_id": game["host_id"], "players": players,
            "can_start": bool(players) and all(p["ready"] for p in players),
            "settings": {
                "rounds": game["rounds_total"], "time_limit": game["time_limit"],
                "max_players": game["max_players"],
            },
        }

    def broadcast(self, code):
        state = self.build_state(code)
        if state:
            socketio.emit("lobby_state", state, to=code)

    # ── Settings ────────────────────────────────────────────

    def parse_settings(self, rounds, time_limit, max_players, min_players=1):
        """Validate settings. Returns (settings_tuple, error_message)."""
        try:
            rounds, time_limit, max_players = int(rounds), int(time_limit), int(max_players)
        except (TypeError, ValueError):
            return None, "Settings must be whole numbers."
        if not config.MIN_ROUNDS <= rounds <= config.MAX_ROUNDS:
            return None, f"Rounds must be {config.MIN_ROUNDS}-{config.MAX_ROUNDS}."
        if not config.MIN_TIME_LIMIT <= time_limit <= config.MAX_TIME_LIMIT:
            return None, (f"Time limit must be {config.MIN_TIME_LIMIT}-"
                          f"{config.MAX_TIME_LIMIT} seconds.")
        if not max(1, min_players) <= max_players <= config.MAX_PLAYERS_LIMIT:
            return None, (f"Max players must be {max(1, min_players)}-"
                          f"{config.MAX_PLAYERS_LIMIT}.")
        return (rounds, time_limit, max_players), None

    # ── Joining and leaving ─────────────────────────────────

    def join(self, game, user_id):
        """Add a player to a waiting lobby. Returns an error message or None."""
        if game["status"] != "waiting":
            return "That game has already started."
        if self.game_model.has_player(game["id"], user_id):
            return None
        if self.game_model.player_count(game["id"]) >= game["max_players"]:
            return "That lobby is full."
        self.game_model.add_player(game["id"], user_id)
        self.broadcast(game["code"])
        return None

    def leave(self, game, user_id):
        """Remove a player from a waiting lobby, handing over host if needed."""
        self.game_model.remove_player(game["id"], user_id)
        remaining = self.game_model.players(game["id"])
        if not remaining:
            self.game_model.delete_by_id(game["id"])
            return "closed"
        if game["host_id"] == user_id:
            self.game_model.set_host(game["id"], remaining[0]["user_id"])
        self.broadcast(game["code"])
        return "left"


lobby_service = LobbyService()
#enhance lobby service to handle joining and leaving lobbies, including host transfer and lobby closure.