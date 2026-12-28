import random

from app.models.basemodels import BaseModel
from app.models.database import Database
from app.models.seed import LOCATIONS


class Location(BaseModel):
    """A place that can be picked for a round."""

    @property
    def table(self):
        return "locations"

    def add(self, name, country, lat, lng):
        db = Database()
        new_id = db.insert(
            "INSERT INTO locations (name, country, lat, lng) VALUES (%s, %s, %s, %s)",
            (name, country, lat, lng),
        )
        db.close()
        return new_id

    def exists(self, name, country):
        db = Database()
        row = db.fetch_one(
            "SELECT id FROM locations WHERE name = %s AND country = %s",
            (name, country),
        )
        db.close()
        return row is not None

    def random_locations(self, how_many):
        """Pick distinct random locations (done in Python so it works on any DB)."""
        everything = self.find_all()
        return random.sample(everything, min(how_many, len(everything)))

    def seed_if_empty(self):
        if self.count_all() == 0:
            for name, country, lat, lng in LOCATIONS:
                self.add(name, country, lat, lng)

# 44
#street view