"""Find genuine 360-degree Mapillary panoramas for LocalGuessr."""

import logging
import math
import random
import time

import requests
import config

log = logging.getLogger(__name__)

MAPILLARY_API = "https://graph.mapillary.com/images"
GEOAPIFY_API = "https://api.geoapify.com/v1/geocode/reverse"


# Tested locations with confirmed spherical panorama coverage.
# These are search anchors, not fixed game locations.
COVERAGE_ANCHORS = [
    # Asia
    (27.7172, 85.3240),       # Kathmandu
    (13.7563, 100.5018),      # Bangkok
    (35.6762, 139.6503),      # Tokyo
    (19.0760, 72.8777),       # Mumbai
    (37.5665, 126.9780),      # Seoul

    # Europe
    (51.5072, -0.1276),       # London
    (48.8566, 2.3522),        # Paris
    (52.5200, 13.4050),       # Berlin
    (41.9028, 12.4964),       # Rome
    (41.0082, 28.9784),       # Istanbul

    # North America
    (37.7749, -122.4194),     # San Francisco
    (34.0522, -118.2437),     # Los Angeles
    (43.6532, -79.3832),      # Toronto
    (40.7128, -74.0060),      # New York

    # South America
    (-23.5505, -46.6333),     # Sao Paulo
    (-34.6037, -58.3816),     # Buenos Aires
]


class MapillaryService:

    def enabled(self):
        token = config.MAPILLARY_ACCESS_TOKEN
        return bool(token and token.strip())

    def find_panorama(self, lat, lng, excluded_ids=None):
        """Find the nearest genuine spherical 360-degree panorama."""

        if not self.enabled():
            log.warning("Mapillary access token is not configured.")
            return None

        excluded_ids = excluded_ids or set()

        search_radii = (2000,)

        for radius in search_radii:

            lat_delta = radius / 111320
            cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
            lng_delta = radius / (111320 * cos_lat)

            bbox = (
                f"{lng - lng_delta},"
                f"{lat - lat_delta},"
                f"{lng + lng_delta},"
                f"{lat + lat_delta}"
            )

            # Retry once when Mapillary returns a temporary server error.
            for request_attempt in range(2):
                try:
                    response = requests.get(
                        MAPILLARY_API,
                        headers={
                            "Authorization": (
                                f"OAuth {config.MAPILLARY_ACCESS_TOKEN}"
                            )
                        },
                        params={
                            "fields": (
                                "id,is_pano,camera_type,sequence,"
                                "computed_geometry"
                            ),
                            "bbox": bbox,
                            "is_pano": "true",
                            "limit": 100,
                        },
                        timeout=(2, 4),
                    )

                    response.raise_for_status()
                    images = response.json().get("data", [])
                    break

                except requests.RequestException as error:
                    status = (
                        error.response.status_code
                        if error.response is not None
                        else "connection error"
                    )
                    log.warning(
                        "Mapillary request failed: %s (attempt %s/3)",
                        status,
                        request_attempt + 1,
                    )
                    if request_attempt < 1:
                        time.sleep(0.4)
                        continue
                    images = []
                    break

                except (ValueError, TypeError):
                    log.warning("Mapillary returned an invalid response.")
                    images = []
                    break

            nearest = None
            nearest_distance = float("inf")

            for image in images:

                if image.get("is_pano") is not True:
                    continue

                if image.get("camera_type") != "spherical":
                    continue

                if image.get("id") in excluded_ids:
                    continue

                coordinates = (
                    image.get("computed_geometry", {})
                    .get("coordinates")
                )

                if not coordinates or len(coordinates) < 2:
                    continue

                if not image.get("sequence"):
                    continue

                image_lng, image_lat = coordinates[:2]

                distance = self._distance(
                    lat, lng, image_lat, image_lng
                )

                if distance <= radius and distance < nearest_distance:
                    nearest_distance = distance

                    nearest = {
                        "image_id": image["id"],
                        "lat": image_lat,
                        "lng": image_lng,
                        "sequence": image["sequence"],
                    }

            if nearest:
                log.info(
                    "Found spherical panorama within %s metres.",
                    radius,
                )
                return nearest

        return None

    def reverse_geocode(self, lat, lng):
        """Find the place name and country for panorama coordinates."""

        api_key = getattr(config, "GEOAPIFY_API_KEY", "")

        if not api_key or not api_key.strip():
            log.warning("Geoapify API key is not configured.")
            return None

        try:
            response = requests.get(
                GEOAPIFY_API,
                params={
                    "lat": lat,
                    "lon": lng,
                    "apiKey": api_key,
                },
                timeout=(3.05, 5),
            )

            response.raise_for_status()

            features = response.json().get("features", [])

            if not features:
                return None

            properties = features[0].get("properties", {})

            country = properties.get("country")
            name = (
                properties.get("city")
                or properties.get("town")
                or properties.get("village")
                or properties.get("suburb")
                or properties.get("county")
                or properties.get("state")
            )

            if not country or not name:
                return None

            return {
                "name": str(name)[:100],
                "country": str(country)[:60],
            }

        except requests.RequestException as error:
            status = (
                error.response.status_code
                if error.response is not None
                else "connection error"
            )
            log.warning("Geoapify request failed: %s", status)
            return None

        except (ValueError, KeyError, TypeError):
            log.warning("Geoapify returned an invalid response.")
            return None

    def find_random_panorama(self, excluded_ids=None, attempts=15):
        """Find a random, unused spherical panorama near tested coverage areas."""

        if not self.enabled():
            log.warning("Mapillary access token is not configured.")
            return None

        excluded_ids = set(excluded_ids or [])
        attempts = min(max(1, attempts), 8)

        for attempt in range(attempts):

            anchor_lat, anchor_lng = random.choice(COVERAGE_ANCHORS)

            # Randomise the search area around the selected anchor.
            lat = anchor_lat + random.uniform(-0.01, 0.01)
            lng = anchor_lng + random.uniform(-0.01, 0.01)

            panorama = self.find_panorama(
                lat,
                lng,
                excluded_ids=excluded_ids,
            )

            if not panorama:
                continue

            if panorama["image_id"] in excluded_ids:
                continue

            place = self.reverse_geocode(
                panorama["lat"],
                panorama["lng"],
            )

            if not place:
                continue

            result = {
                "image_id": panorama["image_id"],
                "lat": panorama["lat"],
                "lng": panorama["lng"],
                "sequence": panorama["sequence"],
                "name": place["name"],
                "country": place["country"],
            }

            log.info(
                "Random panorama found in %s, %s.",
                result["name"],
                result["country"],
            )

            return result

        log.warning(
            "Could not find an unused random panorama after %s attempts.",
            attempts,
        )
        return None

    @staticmethod
    def _distance(lat1, lng1, lat2, lng2):

        earth_radius = 6371000

        lat1 = math.radians(lat1)
        lat2 = math.radians(lat2)

        delta_lat = lat2 - lat1
        delta_lng = math.radians(lng2 - lng1)

        a = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2)
            * math.sin(delta_lng / 2) ** 2
        )

        return earth_radius * 2 * math.atan2(
            math.sqrt(a), math.sqrt(1 - a)
        )


mapillary_service = MapillaryService()
#changes geoapify api key and mapillary api key to make it work