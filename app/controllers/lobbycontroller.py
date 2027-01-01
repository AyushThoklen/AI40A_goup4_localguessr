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

    # ── Private lobbies ─────────────────────────────────────

    @login_required
    def create_lobby(self):
        user_id = self.get_current_user_id()
        active = self.game_model.active_for_user(user_id)
        if active:
            return self._resume(active)
        settings, error = self.lobby_service.parse_settings(
            request.form.get("rounds"), request.form.get("time_limit"),
            request.form.get("max_players"))
        if error:
            return self.flash_and_redirect(error, "danger", "lobby.play")

        _, code = self.game_model.create(user_id, "private", *settings)
        return redirect(url_for("lobby.lobby", code=code))

    @login_required
    def join_lobby(self):
        user_id = self.get_current_user_id()
        active = self.game_model.active_for_user(user_id)
        if active:
            return self._resume(active)
        (code,) = self.get_form_data("code")
        game = self.game_model.find_by_code(code)
        if not game:
            return self.flash_and_redirect("No lobby with that code.", "danger", "lobby.play")
        error = self.lobby_service.join(game, user_id)
        if error:
            return self.flash_and_redirect(error, "danger", "lobby.play")
        return redirect(url_for("lobby.lobby", code=game["code"]))

    @login_required
    def restart(self, code):
        """Leave the current lobby or match, then look for a new one."""
        user_id = self.get_current_user_id()
        game = self.game_model.find_by_code(code)
        if game and self.game_model.has_player(game["id"], user_id):
            if game["status"] == "waiting":
                self.lobby_service.leave(game, user_id)
            elif game["status"] == "playing":
                self.game_model.remove_player(game["id"], user_id)
                if self.game_model.player_count(game["id"]) == 0:
                    self.game_model.abandon(game["id"])
        if request.form.get("to") == "menu":
            return redirect("/")
        return self.matchmaking()

    # ── The lobby page itself ───────────────────────────────

    @login_required
    def lobby(self, code):
        user_id = self.get_current_user_id()
        game = self.game_model.find_by_code(code)
        if not game or not self.game_model.has_player(game["id"], user_id):
            return self.flash_and_redirect(
                "You are not in that lobby. Join it with its code.", "warning", "lobby.play")
        if game["status"] == "playing":
            return redirect(url_for("game.game", code=game["code"]))
        if game["status"] != "waiting":
            return self.flash_and_redirect("That game is over.", "info", "lobby.play")
        return render_template("lobby.html", game=game, limits=config)

    @login_required
    def leave(self, code):
        user_id = self.get_current_user_id()
        game = self.game_model.find_by_code(code)
        if game and game["status"] == "waiting" and self.game_model.has_player(game["id"], user_id):
            if self.lobby_service.leave(game, user_id) == "closed":
                socketio.emit("lobby_closed", {}, to=game["code"])
            flash("You left the lobby.", "info")
        return redirect(url_for("lobby.play"))
#modified ui with liquid glass effect