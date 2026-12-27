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

    # ── OAuth social login (Sprint 1) ───────────────────────

    def oauth_login(self, provider):
        client = oauth.create_client(provider)
        if client is None:
            return self.flash_and_redirect(
                f"{provider.title()} login is not configured on this server.",
                "warning", "user.login")
        redirect_uri = url_for("user.oauth_callback", provider=provider, _external=True)
        return client.authorize_redirect(redirect_uri)

    def oauth_callback(self, provider):
        client = oauth.create_client(provider)
        if client is None:
            return self.flash_and_redirect("Unknown login provider.", "danger", "user.login")
        try:
            token = client.authorize_access_token()
            identity = self._read_identity(provider, client, token)
        except Exception:
            log.exception("OAuth login with %s failed", provider)
            return self.flash_and_redirect(
                f"{provider.title()} login failed. Please try again.", "danger", "user.login")

        if not identity or not identity["email"]:
            return self.flash_and_redirect(
                f"{provider.title()} did not share a verified email address.",
                "danger", "user.login")

        user_row = self.user_model.find_by_oauth(provider, identity["id"])
        if not user_row:
            existing = self.user_model.find_by("email", identity["email"])
            if existing:
                # Safe to link: the provider vouches for this email address.
                self.user_model.link_oauth(existing["id"], provider, identity["id"])
                user_row = existing
            else:
                user = User(name=identity["name"][:50] or "Player", email=identity["email"])
                user.oauth_provider, user.oauth_id = provider, identity["id"]
                user.save()
                user_row = self.user_model.find_by("email", identity["email"])

        self.start_session(user_row)
        return self.flash_and_redirect(
            f"Signed in with {provider.title()}.", "success", "stats.dashboard")

    @staticmethod
    def _read_identity(provider, client, token):
        """Return {id, email, name} from the provider, only with a verified email."""
        if provider == "google":
            info = token.get("userinfo") or client.userinfo()
            if not info.get("email_verified"):
                return None
            return {"id": info["sub"], "email": info["email"].lower(),
                    "name": info.get("name") or info["email"].split("@")[0]}
        if provider == "github":
            profile = client.get("user").json()
            emails = client.get("user/emails").json()
            verified = next((e["email"] for e in emails
                             if e.get("primary") and e.get("verified")), None)
            return {"id": str(profile["id"]), "email": verified.lower() if verified else None,
                    "name": profile.get("name") or profile.get("login", "")}
        return None
# feat(auth):
# add
# UserController
# and home
# # action
# feat(auth):
# add user
# # registration
# feat(auth):
# add login and
# logout