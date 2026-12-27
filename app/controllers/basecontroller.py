"""
BaseController: PARENT class for all controllers (Inheritance).

Gives every controller the same helpers for reading forms, checking the
login session and redirecting with a flash message.
"""
from functools import wraps

from flask import session, flash, redirect, url_for, request


def login_required(method):
    """Decorator for controller methods that need a logged-in user."""
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        if not self.is_logged_in():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("user.login", next=request.full_path.rstrip("?")))
        return method(self, *args, **kwargs)
    return wrapper


def admin_required(method):
    """Decorator for controller methods only admins may use."""
    @wraps(method)
    @login_required
    def wrapper(self, *args, **kwargs):
        if self.get_current_role() != "admin":
            flash("Admins only.", "danger")
            return redirect(url_for("stats.dashboard"))
        return method(self, *args, **kwargs)
    return wrapper

class BaseController:
    """Parent class for all controllers."""

    def get_form_data(self, *fields):
        """Read several form fields at once, stripped of extra spaces."""
        return tuple(request.form.get(field, "").strip() for field in fields)

    def is_logged_in(self):
        return "user_id" in session

    def get_current_user_id(self):
        return session.get("user_id")

    def get_current_role(self):
        return session.get("role")

    def start_session(self, user_row):
        """Store what the navbar and permission checks need after login."""
        session.clear()
        session["user_id"] = user_row["id"]
        self.refresh_session(user_row)

    def refresh_session(self, user_row):
        session["user_name"] = user_row["name"]
        session["role"] = user_row["role"]
        session["avatar_emoji"] = user_row["avatar_emoji"]
        session["avatar_color"] = user_row["avatar_color"]

    def flash_and_redirect(self, message, category, endpoint, **values):
        flash(message, category)
        return redirect(url_for(endpoint, **values))
#base