"""
LobbyController: public matchmaking and private game lobbies (Sprint 2).
Live lobby behaviour (chat, ready, host panel) is in app/sockets (Sprint 3).
"""
import config
from flask import render_template, redirect, url_for, request, flash

from app.controllers.basecontroller import BaseController, login_required
from app.extensions import socketio
from app.models.gamemodels import Game
from app.services.lobbyservice import lobby_service


class LobbyController(BaseController):

    def __init__(self):
        self.game_model = Game()
        self.lobby_service = lobby_service

    def _resume(self, game):
        """Send a user who is already in a game back to it."""
        flash("You are already in a game - leave it before starting another.", "warning")
        target = "game.game" if game["status"] == "playing" else "lobby.lobby"
        return redirect(url_for(target, code=game["code"]))

    @login_required
    def play(self):
        active = self.game_model.active_for_user(self.get_current_user_id())
        return render_template("play.html", active=active, cfg=config)

    # ── Public matchmaking ──────────────────────────────────

    @login_required
    def matchmaking(self):
        user_id = self.get_current_user_id()
        active = self.game_model.active_for_user(user_id)
        if active:
            return self._resume(active)

        game = self.game_model.find_open_public(user_id)
        if game:
            error = self.lobby_service.join(game, user_id)
            if error:
                return self.flash_and_redirect(error, "danger", "lobby.play")
            code = game["code"]
        else:
            _, code = self.game_model.create(
                user_id, "public", config.DEFAULT_ROUNDS,
                config.DEFAULT_TIME_LIMIT, config.DEFAULT_MAX_PLAYERS)
        return redirect(url_for("lobby.lobby", code=code))