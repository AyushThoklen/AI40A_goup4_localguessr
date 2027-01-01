from flask import Blueprint
from app.controllers.lobbycontroller import LobbyController


class LobbyRoutes:
    def __init__(self):
        self.bp = Blueprint("lobby", __name__)
        self.controller = LobbyController()

    def registerBlueprint(self):
        c = self.controller
        post = ["POST"]
        self.bp.route("/play")(c.play)
        self.bp.route("/play/matchmaking", methods=post)(c.matchmaking)
        self.bp.route("/play/create", methods=post)(c.create_lobby)
        self.bp.route("/play/join", methods=post)(c.join_lobby)
        self.bp.route("/lobby/<code>")(c.lobby)
        self.bp.route("/lobby/<code>/leave", methods=post)(c.leave)
        self.bp.route("/play/restart/<code>", methods=post)(c.restart)
        return self.bp
