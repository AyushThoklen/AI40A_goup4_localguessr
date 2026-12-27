"""
Keeps Street View inside Google's free monthly allowance.

How:
  1. The metadata endpoint (free, unlimited) finds a real panorama for a place,
     so no paid load is spent on locations without coverage.
  2. Every round that will load panoramas first *reserves* them against a
     monthly budget kept in the database. Over budget -> the round uses the free
     aerial view instead. The reservation is one atomic UPDATE, so two games
     starting at once cannot overspend.
  3. The browser only loads Google's script when a round really needs it.
"""
import datetime
import logging

import requests

import config
from app.models.database import Database

log = logging.getLogger(__name__)

METADATA_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"


class StreetViewService:

    @staticmethod
    def enabled():
        return bool(config.GOOGLE_MAPS_API_KEY and config.GOOGLE_SERVER_KEY)

    @staticmethod
    def loads_per_player():
        return config.STREETVIEW_LOADS_IF_MOVEMENT if config.STREETVIEW_ALLOW_MOVEMENT else 1

    # ── Monthly budget ──────────────────────────────────────

    @staticmethod
    def month_key():
        return datetime.date.today().strftime("%Y-%m")

    def used_this_month(self):
        db = Database()
        row = db.fetch_one("SELECT loads FROM streetview_usage WHERE month = %s",
                           (self.month_key(),))
        db.close()
        return row["loads"] if row else 0

    def reserve(self, loads):
        """Atomically claim `loads` panorama loads. False if that would pass the limit."""
        month, limit = self.month_key(), config.STREETVIEW_MONTHLY_LIMIT
        db = Database()
        try:
            if not db.fetch_one("SELECT month FROM streetview_usage WHERE month = %s", (month,)):
                try:
                    db.execute("INSERT INTO streetview_usage (month, loads) VALUES (%s, 0)", (month,))
                except Exception:
                    pass        # another game created the row first
            changed = db.execute(
                "UPDATE streetview_usage SET loads = loads + %s "
                "WHERE month = %s AND loads + %s <= %s",
                (loads, month, loads, limit),
            )
            return changed == 1
        finally:
            db.close()

    # ── Free metadata lookup ────────────────────────────────

    def find_panorama(self, lat, lng):
        """Return {'pano_id', 'lat', 'lng'} for the nearest outdoor panorama, else None."""
        try:
            response = requests.get(METADATA_URL, params={
                "location": f"{lat},{lng}",
                "radius": config.STREETVIEW_SEARCH_RADIUS_M,
                "source": "outdoor",
                "key": config.GOOGLE_SERVER_KEY,
            }, timeout=5)
            data = response.json()
        except (requests.RequestException, ValueError):
            log.warning("Street View metadata lookup failed", exc_info=True)
            return None
        if data.get("status") != "OK" or not data.get("pano_id"):
            if data.get("status") not in ("ZERO_RESULTS", "NOT_FOUND"):
                log.warning("Street View metadata status %s: %s",
                            data.get("status"), data.get("error_message", ""))
            return None
        return {"pano_id": data["pano_id"],
                "lat": data["location"]["lat"], "lng": data["location"]["lng"]}

    # ── Used by GameService for each round ──────────────────

    def plan_round(self, lat, lng, player_count):
        """Decide how to show a round. Returns a panorama dict, or None for aerial."""
        if not self.enabled():
            return None
        panorama = self.find_panorama(lat, lng)          # free, so do it first
        if not panorama:
            return None
        if not self.reserve(player_count * self.loads_per_player()):
            log.info("Street View monthly budget reached - using aerial view")
            return None
        return panorama


streetview_service = StreetViewService()
