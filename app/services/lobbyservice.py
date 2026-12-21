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