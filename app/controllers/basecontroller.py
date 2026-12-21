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