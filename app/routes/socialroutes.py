from flask import Blueprint
from app.controllers.socialcontroller import SocialController


class SocialRoutes:
    def __init__(self):
        self.bp = Blueprint("social", __name__)
        self.controller = SocialController()

    def registerBlueprint(self):
        c = self.controller
        for path, view, methods in (
                ("/leaderboard", c.progress, ["GET"]),
                ("/friends", c.friends, ["GET"]),
                ("/friends/add", c.add_friend, ["POST"]),
                ("/friends/<int:row_id>/<action>", c.answer_friend, ["POST"]),
                ("/invite/<int:user_id>", c.invite, ["POST"]),
                ("/invites", c.invites, ["GET"]),
                ("/report/<int:user_id>", c.report, ["GET", "POST"]),
                ("/moderation", c.moderation, ["GET"]),
                ("/moderation/<int:report_id>/<action>", c.resolve, ["POST"]),
                ("/maps", c.maps, ["GET"]),
                ("/maps/add", c.add_place, ["POST"]),
                ("/maps/delete/<kind>/<int:item_id>", c.delete_item, ["POST"])):
            self.bp.route(path, methods=methods)(view)
        return self.bp
