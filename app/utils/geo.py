import math

EARTH_RADIUS_KM = 6371.0088
SCORE_SCALE_KM = 1492.7   # how fast points fall off with distance
MAX_SCORE = 5000


def haversine_km(lat1, lng1, lat2, lng2):
    """Great-circle distance between two points on Earth, in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_lat = p2 - p1
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def score_for_distance(distance_km):
    """5000 points for a perfect guess, decaying exponentially with distance."""
    if distance_km <= 0.025:
        return MAX_SCORE
    return round(MAX_SCORE * math.exp(-distance_km / SCORE_SCALE_KM))
# 12