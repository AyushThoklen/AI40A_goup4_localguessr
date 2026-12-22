import os

# ── Flask settings ──────────────────────────────────────────
SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-to-a-random-secret-key")
BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000")

# ── MySQL database settings (raw PyMySQL, no ORM) ───────────
MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "root")
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "localguessr")

# ── Street View (Sprint 3) ──────────────────────────────────
# Designed to stay inside Google's free monthly allowance (Dynamic Street View:
# 5,000 loads/month at the time of writing - check Google's pricing page).
#
# Two keys, each locked down in Google Cloud Console:
#   GOOGLE_MAPS_API_KEY    browser key  -> "Maps JavaScript API", HTTP-referrer restricted
#   GOOGLE_SERVER_KEY      server key   -> "Street View Static API", IP restricted
#                          (only used for the free *metadata* lookups)
# With no browser key, or once the monthly budget below is used up, rounds
# automatically use a free aerial-imagery view instead.
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "")
GOOGLE_SERVER_KEY = os.environ.get("GOOGLE_SERVER_KEY", "")

# Stop using Street View when this many panorama loads have been counted this
# month. Keep it below Google's free cap: reloads (page refresh) are not counted.
STREETVIEW_MONTHLY_LIMIT = int(os.environ.get("STREETVIEW_MONTHLY_LIMIT", "4000"))
# Walking along the road loads extra panoramas (each one is billed), so it is
# off by default. If you turn it on, each player is budgeted for several loads.
STREETVIEW_ALLOW_MOVEMENT = os.environ.get("STREETVIEW_ALLOW_MOVEMENT", "") == "1"
STREETVIEW_LOADS_IF_MOVEMENT = 4
STREETVIEW_SEARCH_RADIUS_M = 50000     # snap a location to the nearest panorama within this

# ── OAuth social login (Sprint 1) ───────────────────────────
# Redirect URI to register with each provider:
#   {BASE_URL}/auth/<provider>/callback      (google | github)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GITHUB_CLIENT_ID = os.environ.get("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.environ.get("GITHUB_CLIENT_SECRET", "")

# ── Password recovery e-mail (Sprint 1) ─────────────────────
# Leave MAIL_SERVER empty in development: the reset link is printed
# to the console instead of being e-mailed.
MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "LocalGuessr <no-reply@localguessr.local>")
PASSWORD_RESET_MINUTES = 30

# ── Game rules (Sprint 2 and 3) ─────────────────────────────
GAME_START_DELAY = 3          # seconds between "start" and round 1
ROUND_RESULT_DELAY = 10       # seconds the result screen stays up
GUESS_GRACE_SECONDS = 1.0     # network-latency allowance after the timer
MIN_ROUNDS, MAX_ROUNDS = 1, 10
MIN_TIME_LIMIT, MAX_TIME_LIMIT = 15, 300
MAX_PLAYERS_LIMIT = 8
DEFAULT_ROUNDS, DEFAULT_TIME_LIMIT, DEFAULT_MAX_PLAYERS = 5, 60, 6
# day 2