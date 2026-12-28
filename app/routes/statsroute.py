from flask import Blueprint
from app.controllers.statscontroller import StatsController


class StatsRoutes:
    def __init__(self):
        self.bp = Blueprint("stats", __name__)
        self.controller = StatsController()

    def registerBlueprint(self):
        c = self.controller
        self.bp.route("/dashboard")(c.dashboard)
        self.bp.route("/history")(c.history)
        self.bp.route("/history/<code>")(c.history_detail)
        self.bp.route("/analytics")(c.analytics)
        self.bp.route("/analytics/data")(c.analytics_data)
        return self.bp
