from flask import Blueprint
from app.controllers.usercontroller import UserController


class UserRoutes:
    def __init__(self):
        """Create the blueprint and controller objects."""
        self.bp = Blueprint("user", __name__)
        self.controller = UserController()

    def registerBlueprint(self):
        c = self.controller
        both = ["GET", "POST"]
        self.bp.route("/")(c.home)
        self.bp.route("/register", methods=both)(c.register)
        self.bp.route("/login", methods=both)(c.login)
        self.bp.route("/logout")(c.logout)
        self.bp.route("/forgot-password", methods=both)(c.forgot_password)
        self.bp.route("/reset-password/<token>", methods=both)(c.reset_password)
        self.bp.route("/auth/<provider>")(c.oauth_login)
        self.bp.route("/auth/<provider>/callback")(c.oauth_callback)
        return self.bp
# feat(auth):
# add user
# routes
# 123
