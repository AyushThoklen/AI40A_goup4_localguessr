from flask import Blueprint
from app.controllers.admincontroller import AdminController


class AdminRoutes:
    def __init__(self):
        self.bp = Blueprint("admin", __name__)
        self.controller = AdminController()

    def registerBlueprint(self):
        c = self.controller
        self.bp.route("/locations")(c.locations)
        self.bp.route("/locations/add", methods=["POST"])(c.add_location)
        self.bp.route("/locations/<int:location_id>/delete", methods=["POST"])(c.delete_location)
        return self.bp
