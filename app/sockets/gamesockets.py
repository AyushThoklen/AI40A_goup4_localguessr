"""Real-time in-game events (Sprint 3): joining a running game and submitting guesses."""
from flask import session
from flask_socketio import emit, join_room

from app.extensions import socketio
from app.models.gamemodels import Game
from app.services.gameservice import game_service

game_model = Game()


@socketio.on("join_game")
def join_game(data):
    user_id = session.get("user_id")
    code = str((data or {}).get("code", "")).upper()
    game = game_model.find_by_code(code)
    if not user_id or not game or not game_model.has_player(game["id"], user_id):
        return {"ok": False, "error": "You are not in this game."}
    join_room(game["code"])
    emit("game_state", game_service.state_for(game, user_id))
    return {"ok": True}


@socketio.on("submit_guess")
def submit_guess(data):
    user_id = session.get("user_id")
    if not user_id:
        return {"ok": False, "error": "Please log in."}
    data = data or {}
    ok, error = game_service.submit_guess(
        str(data.get("code", "")).upper(), user_id, data.get("lat"), data.get("lng"))
    return {"ok": ok, "error": error}
#make mapillary request quicker