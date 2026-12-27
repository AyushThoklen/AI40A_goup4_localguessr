from flask import Blueprint
from app.controllers.profilecontroller import ProfileController


class ProfileRoutes:
    def __init__(self):
        self.bp = Blueprint("profile", __name__)
        self.controller = ProfileController()

    def registerBlueprint(self):
        c = self.controller
        self.bp.route("/profile")(c.profile)
        self.bp.route("/profile/update", methods=["POST"])(c.update_profile)
        self.bp.route("/profile/delete", methods=["POST"])(c.delete_account)
        return self.bp

# 123