"""
ProfileController: profile customization and account deletion (Sprint 1).
"""
from flask import render_template, redirect, url_for, session, request, flash

from app.controllers.basecontroller import BaseController, login_required
from app.models.gamemodels import Game
from app.models.usermodels import User
from app.services.lobbyservice import lobby_service
from app.utils.security import valid_email, password_problem

AVATAR_EMOJIS = ["🌍", "🧭", "🗺️", "🏔️", "🌋", "🏝️", "🚀", "🦊", "🐼", "🦉", "🐙", "🦖"]
AVATAR_COLORS = ["#4f8cff", "#34c38f", "#f1b44c", "#f46a6a", "#a472ff", "#ff7ab8", "#2dd4d4", "#94a3b8"]


class ProfileController(BaseController):

    def __init__(self):
        self.user_model = User()
        self.game_model = Game()

    def _render(self, user_row):
        return render_template("profile.html", user=user_row, emojis=AVATAR_EMOJIS,
                               colors=AVATAR_COLORS,
                               has_password=User.from_db(user_row).has_password())

    @login_required
    def profile(self):
        user_row = self.user_model.find_by_id(self.get_current_user_id())
        if not user_row:
            session.clear()
            return redirect(url_for("user.login"))
        return self._render(user_row)
