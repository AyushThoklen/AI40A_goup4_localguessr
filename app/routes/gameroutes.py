from flask import Blueprint
from app.controllers.gamecontroller import GameController


class GameRoutes:
    def __init__(self):
        self.bp = Blueprint("game", __name__)
        self.controller = GameController()

    def registerBlueprint(self):
        self.bp.route("/game/<code>")(self.controller.game)
        return self.bp
# 12