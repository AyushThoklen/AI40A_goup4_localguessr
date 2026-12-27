"""
StatsController: performance overview, match history, analytics (Sprint 2).
"""
from flask import render_template, request, jsonify, abort

from app.controllers.basecontroller import BaseController, login_required
from app.models.gamemodels import Game
from app.models.statsmodels import StatsModel

PAGE_SIZE = 10


class StatsController(BaseController):

    def __init__(self):
        self.stats = StatsModel()
        self.game_model = Game()

    @login_required
    def dashboard(self):
        user_id = self.get_current_user_id()
        return render_template(
            "dashboard.html",
            overview=self.stats.overview(user_id),
            recent=self.stats.history(user_id, limit=5),
            active=self.game_model.active_for_user(user_id),
        )

    @login_required
    def history(self):
        user_id = self.get_current_user_id()
        page = max(request.args.get("page", 1, type=int), 1)
        total = self.stats.history_count(user_id)
        pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
        page = min(page, pages)
        games = self.stats.history(user_id, PAGE_SIZE, (page - 1) * PAGE_SIZE)
        return render_template("history.html", games=games, page=page, pages=pages, total=total)

    @login_required
    def history_detail(self, code):
        detail = self.stats.game_detail(code.upper(), self.get_current_user_id())
        if not detail:
            abort(404)
        return render_template("history_detail.html", **detail)

    @login_required
    def analytics(self):
        return render_template("analytics.html")

    @login_required
    def analytics_data(self):
        return jsonify(self.stats.analytics(self.get_current_user_id()))
