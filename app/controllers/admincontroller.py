"""
AdminController: manage the pool of locations used by the game.
"""
import math

from flask import render_template, request, flash, redirect, url_for

import config
from app.controllers.basecontroller import BaseController, admin_required
from app.models.locationmodels import Location
from app.services.streetviewservice import streetview_service


class AdminController(BaseController):

    def __init__(self):
        self.location_model = Location()

    @admin_required
    def locations(self):
        return render_template(
            "admin/locations.html",
            locations=self.location_model.find_all("country, name"),
            sv_enabled=streetview_service.enabled(),
            sv_used=streetview_service.used_this_month(),
            sv_limit=config.STREETVIEW_MONTHLY_LIMIT,
            sv_month=streetview_service.month_key(),
        )

    @admin_required
    def add_location(self):
        name, country = self.get_form_data("name", "country")
        try:
            lat, lng = float(request.form.get("lat", "")), float(request.form.get("lng", ""))
        except ValueError:
            lat = lng = math.nan

        if not name or not country or len(name) > 100 or len(country) > 60:
            flash("Name and country are required.", "danger")
        elif not (-90 <= lat <= 90 and -180 <= lng <= 180):
            flash("Latitude must be -90..90 and longitude -180..180.", "danger")
        elif self.location_model.exists(name, country):
            flash("That location already exists.", "danger")
        else:
            self.location_model.add(name, country, lat, lng)
            flash(f"Added {name}, {country}.", "success")
        return redirect(url_for("admin.locations"))

    @admin_required
    def delete_location(self, location_id):
        self.location_model.delete_by_id(location_id)
        flash("Location removed.", "info")
        return redirect(url_for("admin.locations"))
 #ad
 