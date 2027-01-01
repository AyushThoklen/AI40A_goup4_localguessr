from flask import render_template, request, redirect, url_for, jsonify, session, abort

from app.controllers.basecontroller import BaseController, login_required, admin_required
from app.models import socialmodels as social
from app.models.socialmodels import run
from app.models.gamemodels import Game


class SocialController(BaseController):
    """Sprint 4 (social) and the Sprint 5 map builder."""

    def _back(self, message, category="info", endpoint="social.friends", **values):
        return self.flash_and_redirect(message, category, endpoint, **values)

    @login_required
    def progress(self):
        mine = social.stats_for(self.get_current_user_id())
        return render_template("leaderboard.html", level=social.level(mine["points"]),
                               awards=social.achievements(mine), board=social.leaderboard())

    @login_required
    def friends(self):
        me = self.get_current_user_id()
        return render_template("friends.html", me=me, rows=social.friendships(me),
                               lobby=Game().active_for_user(me))

    @login_required
    def add_friend(self):
        me = self.get_current_user_id()
        (email,) = self.get_form_data("email")
        other = run("fetch_one", "SELECT id FROM users WHERE email=%s", (email.lower(),))
        if not other or other["id"] == me:
            return self._back("No other player has that email.", "danger")
        if any(f["other"] == other["id"] for f in social.friendships(me)):
            return self._back("You already have a request or friendship with them.")
        run("insert", "INSERT INTO friendships (user_id, friend_id, status) VALUES (%s,%s,'pending')",
            (me, other["id"]))
        return self._back("Request sent.", "success")

    @login_required
    def answer_friend(self, row_id, action):
        me = self.get_current_user_id()
        if action == "accept":
            run("execute", "UPDATE friendships SET status='accepted' WHERE id=%s AND friend_id=%s", (row_id, me))
        else:
            run("execute", "DELETE FROM friendships WHERE id=%s AND (user_id=%s OR friend_id=%s)", (row_id, me, me))
        return self._back("Friends list updated.")

    @login_required
    def invite(self, user_id):
        me = self.get_current_user_id()
        game = Game().active_for_user(me)
        if not game or game["status"] != "waiting" or not social.are_friends(me, user_id):
            return self._back("Open a lobby first, then invite a friend.", "warning")
        run("execute", "DELETE FROM invites WHERE to_id=%s AND game_id=%s", (user_id, game["id"]))
        run("insert", "INSERT INTO invites (from_id, to_id, game_id) VALUES (%s,%s,%s)", (me, user_id, game["id"]))
        return self._back("Invite sent.", "success")

    @login_required
    def invites(self):
        return jsonify(social.pending_invites(self.get_current_user_id()))

    @login_required
    def report(self, user_id):
        if not run("fetch_one", "SELECT id FROM users WHERE id=%s", (user_id,)):
            abort(404)
        if request.method == "GET":
            return render_template("report.html", target=user_id)
        (reason,) = self.get_form_data("reason")
        if not reason or user_id == self.get_current_user_id():
            return self._back("Add a reason. You cannot report yourself.", "warning")
        if run("fetch_one", "SELECT id FROM reports WHERE reporter_id=%s AND target_id=%s",
               (self.get_current_user_id(), user_id)):
            return self._back("You already reported this player. A moderator will review it.")
        reason = f"{request.form.get('kind', 'Other')}: {reason}"
        run("insert", "INSERT INTO reports (reporter_id, target_id, reason) VALUES (%s,%s,%s)",
            (self.get_current_user_id(), user_id, reason[:300]))
        return self._back("Report sent to the moderators.", "success")

    @admin_required
    def moderation(self):
        rows = run("fetch_all", "SELECT r.id, r.reason, r.target_id, u.name FROM reports r "
                   "JOIN users u ON u.id=r.target_id ORDER BY r.id")
        return render_template("admin/reports.html", rows=rows)

    @admin_required
    def resolve(self, report_id, action):
        row = run("fetch_one", "SELECT target_id FROM reports WHERE id=%s", (report_id,))
        if row and action == "ban" and row["target_id"] != self.get_current_user_id():
            if not social.is_banned(row["target_id"]):
                run("execute", "INSERT INTO bans (user_id) VALUES (%s)", (row["target_id"],))
        run("execute", "DELETE FROM reports WHERE id=%s", (report_id,))
        return redirect(url_for("social.moderation"))

    @login_required
    def maps(self):
        me = self.get_current_user_id()
        places = run("fetch_all", "SELECT l.id, l.map_id, l.name, l.country FROM custom_map_locations l "
                     "JOIN custom_maps m ON m.id=l.map_id WHERE m.owner_id=%s ORDER BY l.id", (me,))
        return render_template("maps.html", maps=social.maps_for(me), places=places)

    @login_required
    def delete_item(self, kind, item_id):
        me = self.get_current_user_id()
        if kind == "map":
            run("execute", "DELETE FROM custom_maps WHERE id=%s AND owner_id=%s", (item_id, me))
        else:
            run("execute", "DELETE FROM custom_map_locations WHERE id=%s AND map_id IN "
                "(SELECT id FROM custom_maps WHERE owner_id=%s)", (item_id, me))
        return self._back("Deleted.", "info", "social.maps")

    @login_required
    def add_place(self):
        me = self.get_current_user_id()
        map_name, name, country, lat, lng = self.get_form_data("map", "name", "country", "lat", "lng")
        try:
            lat, lng = float(lat), float(lng)
            valid = -90 <= lat <= 90 and -180 <= lng <= 180
        except ValueError:
            valid = False
        if not (valid and map_name and name and country):
            return self._back("Fill every field with valid coordinates.", "danger", "social.maps")
        row = run("fetch_one", "SELECT id FROM custom_maps WHERE owner_id=%s AND name=%s", (me, map_name[:60]))
        map_id = row["id"] if row else run(
            "insert", "INSERT INTO custom_maps (owner_id, name) VALUES (%s,%s)", (me, map_name[:60]))
        run("insert", "INSERT INTO custom_map_locations (map_id, name, country, lat, lng) VALUES (%s,%s,%s,%s,%s)",
            (map_id, name[:100], country[:60], lat, lng))
        return self._back("Place added.", "success", "social.maps")
#modified social