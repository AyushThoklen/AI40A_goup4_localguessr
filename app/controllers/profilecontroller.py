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

    @login_required
    def update_profile(self):
        user_id = self.get_current_user_id()
        current = self.user_model.find_by_id(user_id)
        name, email, bio, country = self.get_form_data("name", "email", "bio", "country")
        email = email.lower()
        emoji = request.form.get("avatar_emoji", "")
        color = request.form.get("avatar_color", "")
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        error = None
        if not name or len(name) > 50:
            error = "Name is required (50 characters max)."
        elif not valid_email(email):
            error = "Please enter a valid email address."
        elif len(bio) > 200:
            error = "Bio must be 200 characters or fewer."
        elif len(country) > 60:
            error = "Country name is too long."
        elif emoji not in AVATAR_EMOJIS or color not in AVATAR_COLORS:
            error = "Please pick an avatar from the list."

        user = User(name=name, email=email)
        if not error and user.email_exists(exclude_id=user_id):
            error = "That email is already used by another account."

        change_password = bool(new_pw)
        if not error and change_password:
            if User.from_db(current).has_password() and \
                    not User.from_db(current).check_password(current_pw):
                error = "Current password is incorrect."
            elif new_pw != confirm_pw:
                error = "New passwords do not match."
            else:
                error = password_problem(new_pw)

        if error:
            flash(error, "danger")
            return self._render({**current, "name": name, "email": email, "bio": bio,
                                 "country": country, "avatar_emoji": emoji or current["avatar_emoji"],
                                 "avatar_color": color or current["avatar_color"]})

        if change_password:
            user.set_password(new_pw)
        user.update_profile(user_id, bio=bio, country=country, avatar_emoji=emoji,
                            avatar_color=color, update_password=change_password)
        self.refresh_session(self.user_model.find_by_id(user_id))
        return self.flash_and_redirect("Profile saved.", "success", "profile.profile")

    @login_required
    def delete_account(self):
        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id)
        user = User.from_db(user_row)

        # Confirm with the password, or by typing DELETE for social-login accounts.
        if user.has_password():
            confirmed = user.check_password(request.form.get("password", ""))
        else:
            confirmed = request.form.get("confirm_text", "").strip() == "DELETE"
        if not confirmed:
            return self.flash_and_redirect(
                "Confirmation did not match, so your account was not deleted.",
                "danger", "profile.profile")

        # Step out of any lobby first so others are not left without a host.
        game = self.game_model.active_for_user(user_id)
        if game and game["status"] == "waiting":
            lobby_service.leave(game, user_id)

        self.user_model.delete_by_id(user_id)   # cascades to guesses, chat, resets
        session.clear()
        flash("Your account and all its data have been deleted.", "info")
        return redirect(url_for("user.home"))
# 121