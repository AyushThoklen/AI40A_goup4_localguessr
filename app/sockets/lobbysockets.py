"""Real-time lobby events (Sprint 3): chat, ready system, host settings panel."""
from flask import session
from flask_socketio import emit, join_room

from app.extensions import socketio
from app.models.chatmodels import ChatMessage
from app.models.gamemodels import Game
from app.models.usermodels import User
from app.services.gameservice import game_service
from app.services.lobbyservice import lobby_service

game_model = Game()
chat_model = ChatMessage()
user_model = User()

MAX_CHAT_LENGTH = 300


def _lobby_context(data, need_host=False):
    """Validate a lobby event. Returns (game, user_id, error)."""
    user_id = session.get("user_id")
    code = str((data or {}).get("code", "")).upper()
    game = game_model.find_by_code(code)
    if not user_id or not game or not game_model.has_player(game["id"], user_id):
        return None, None, "You are not in this lobby."
    if game["status"] != "waiting":
        return None, None, "The game has already started."
    if need_host and game["host_id"] != user_id:
        return None, None, "Only the host can do that."
    return game, user_id, None


def _maybe_autostart(game):
    """Public lobbies start by themselves once 2+ players are all ready."""
    state = lobby_service.build_state(game["code"])
    if game["mode"] == "public" and len(state["players"]) >= 2 and state["can_start"]:
        game_service.start(game_model.find_by_id(game["id"]))


@socketio.on("connect")
def on_connect():
    user_id = session.get("user_id")
    if not user_id:
        return False                      # refuse anonymous sockets
    join_room(f"user:{user_id}")          # personal room, used for kicks


@socketio.on("join_lobby")
def join_lobby(data):
    game, user_id, error = _lobby_context(data)
    if error:
        code = str((data or {}).get("code", "")).upper()
        existing = game_model.find_by_code(code)
        if existing and existing["status"] == "playing":
            return {"ok": True, "status": "playing"}
        return {"ok": False, "error": error}
    join_room(game["code"])
    emit("chat_history", {"messages": [
        {"id": m["id"], "user_id": m["user_id"], "name": m["name"],
         "emoji": m["avatar_emoji"], "color": m["avatar_color"], "message": m["message"]}
        for m in chat_model.recent(game["id"])]})
    lobby_service.broadcast(game["code"])
    return {"ok": True, "status": "waiting"}


@socketio.on("chat_message")
def chat_message(data):
    game, user_id, error = _lobby_context(data)
    if error:
        return {"ok": False, "error": error}
    text = str((data or {}).get("message", "")).strip()[:MAX_CHAT_LENGTH]
    if not text:
        return {"ok": False, "error": "Message is empty."}
    author = user_model.find_by_id(user_id)
    message_id = chat_model.add(game["id"], user_id, text)
    socketio.emit("chat_message", {
        "id": message_id, "user_id": user_id, "name": author["name"],
        "emoji": author["avatar_emoji"], "color": author["avatar_color"], "message": text,
    }, to=game["code"])
    return {"ok": True}


@socketio.on("set_ready")
def set_ready(data):
    game, user_id, error = _lobby_context(data)
    if error:
        return {"ok": False, "error": error}
    game_model.set_ready(game["id"], user_id, bool((data or {}).get("ready")))
    lobby_service.broadcast(game["code"])
    _maybe_autostart(game)
    return {"ok": True}


@socketio.on("update_settings")
def update_settings(data):
    game, user_id, error = _lobby_context(data, need_host=True)
    if error:
        return {"ok": False, "error": error}
    settings, error = lobby_service.parse_settings(
        data.get("rounds"), data.get("time_limit"), data.get("max_players"),
        min_players=game_model.player_count(game["id"]))
    if error:
        return {"ok": False, "error": error}
    game_model.update_settings(game["id"], *settings)
    game_model.reset_ready(game["id"], user_id)   # others must re-confirm
    lobby_service.broadcast(game["code"])
    return {"ok": True}


@socketio.on("kick_player")
def kick_player(data):
    game, user_id, error = _lobby_context(data, need_host=True)
    if error:
        return {"ok": False, "error": error}
    try:
        target = int(data.get("user_id"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "Unknown player."}
    if target == user_id or not game_model.has_player(game["id"], target):
        return {"ok": False, "error": "You cannot remove that player."}
    game_model.remove_player(game["id"], target)
    socketio.emit("kicked", {"code": game["code"]}, to=f"user:{target}")
    lobby_service.broadcast(game["code"])
    return {"ok": True}


@socketio.on("start_game")
def start_game(data):
    game, user_id, error = _lobby_context(data, need_host=True)
    if error:
        return {"ok": False, "error": error}
    if not lobby_service.build_state(game["code"])["can_start"]:
        return {"ok": False, "error": "Everyone must be ready first."}
    ok, message = game_service.start(game)
    return {"ok": ok, "error": message}


# 123