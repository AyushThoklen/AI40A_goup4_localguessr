"""
GameController: the in-game page (Sprint 3). Rounds are driven over Socket.IO.
"""
import config
from flask import render_template, redirect, url_for

from app.controllers.basecontroller import BaseController, login_required
from app.models.gamemodels import Game


class GameController(BaseController):

    def __init__(self):
        self.game_model = Game()

    @login_required
    def game(self, code):
        user_id = self.get_current_user_id()
        game = self.game_model.find_by_code(code)
        if not game or not self.game_model.has_player(game["id"], user_id):
            return self.flash_and_redirect("You are not in that game.", "warning", "lobby.play")
        if game["status"] == "finished":
            return redirect(url_for("stats.history_detail", code=game["code"]))
        if game["status"] == "waiting":
            return redirect(url_for("lobby.lobby", code=game["code"]))
        if game["status"] != "playing":
            return self.flash_and_redirect("That game was cancelled.", "info", "lobby.play")
        return render_template("game.html", game=game, mapillary_token=config.MAPILLARY_ACCESS_TOKEN)
