"""
UserController: registration, login, OAuth social login, password recovery.
"""
import logging

from flask import render_template, redirect, url_for, session, request, flash

import config
from app.controllers.basecontroller import BaseController
from app.extensions import oauth
from app.models.passwordresetmodels import PasswordReset
from app.models.usermodels import User
from app.utils.mailer import send_mail
from app.utils.security import valid_email, password_problem, safe_next_url

log = logging.getLogger(__name__)


class UserController(BaseController):

    def __init__(self):
        # Composition: the controller USES model objects.
        self.user_model = User()
        self.reset_model = PasswordReset()

    # ── Home ────────────────────────────────────────────────

    def home(self):
        return render_template("home.html")

    # ── Registration (Sprint 1) ─────────────────────────────

    def register(self):
        if self.is_logged_in():
            return redirect(url_for("stats.dashboard"))

        if request.method == "POST":
            name, email = self.get_form_data("name", "email")
            email = email.lower()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm", "")

            error = None
            if not name or not email or not password:
                error = "All fields are required."
            elif len(name) > 50:
                error = "Name must be 50 characters or fewer."
            elif not valid_email(email):
                error = "Please enter a valid email address."
            elif password != confirm:
                error = "Passwords do not match."
            else:
                error = password_problem(password)

            if not error:
                user = User(name=name, email=email, password=password)
                if user.email_exists():
                    error = "That email is already registered."
                else:
                    user.save()
                    self.start_session(self.user_model.find_by("email", email))
                    return self.flash_and_redirect(
                        "Welcome to LocalGuessr! Your account is ready.",
                        "success", "stats.dashboard")
            flash(error, "danger")
            return render_template("register.html", name=name, email=email)
        return render_template("register.html")

    # ── Login / logout ──────────────────────────────────────

    def login(self):
        if self.is_logged_in():
            return redirect(url_for("stats.dashboard"))

        next_url = safe_next_url(request.values.get("next"))
        if request.method == "POST":
            email, _ = self.get_form_data("email", "password")
            email = email.lower()
            password = request.form.get("password", "")  # never strip passwords

            if not email or not password:
                flash("Email and password are required.", "danger")
                return render_template("login.html", next_url=next_url)

            user_data = self.user_model.find_by("email", email)
            if user_data and User.from_db(user_data).check_password(password):
                self.start_session(user_data)
                flash("Login successful!", "success")
                return redirect(next_url or url_for("stats.dashboard"))
            flash("Invalid email or password.", "danger")
        return render_template("login.html", next_url=next_url)

    def logout(self):
        session.clear()
        return redirect(url_for("user.login"))

    # ── Password recovery (Sprint 1) ────────────────────────

    def forgot_password(self):
        if request.method == "POST":
            (email,) = self.get_form_data("email")
            user_data = self.user_model.find_by("email", email.lower())
            if user_data:
                token = self.reset_model.create(user_data["id"])
                link = f"{config.BASE_URL}{url_for('user.reset_password', token=token)}"
                send_mail(
                    user_data["email"], "Reset your LocalGuessr password",
                    f"Hi {user_data['name']},\n\nUse this link to choose a new password "
                    f"(valid for {config.PASSWORD_RESET_MINUTES} minutes):\n{link}\n\n"
                    "If you did not ask for this, you can ignore this email.",
                )
            # Same answer either way, so nobody can probe which emails exist.
            flash("If that email is registered, a reset link is on its way.", "info")
            return redirect(url_for("user.login"))
        return render_template("forgot_password.html")

    def reset_password(self, token):
        reset = self.reset_model.find_valid(token)
        if not reset:
            flash("That reset link is invalid or has expired.", "danger")
            return redirect(url_for("user.forgot_password"))

        if request.method == "POST":
            password = request.form.get("password", "")
            confirm = request.form.get("confirm", "")
            error = password_problem(password)
            if not error and password != confirm:
                error = "Passwords do not match."
            if error:
                flash(error, "danger")
                return render_template("reset_password.html", token=token)

            user = User()
            user.set_password(password)
            user.update_password(reset["user_id"])
            self.reset_model.mark_used(reset["id"])
            return self.flash_and_redirect(
                "Password updated. You can log in now.", "success", "user.login")
        return render_template("reset_password.html", token=token)
