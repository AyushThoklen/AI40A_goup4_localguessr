# LocalGuessr

A GeoGuessr-style multiplayer geography game. Flask + raw PyMySQL (no SQLAlchemy),
structured like the `40A` reference project: **routes → controllers → models**, with
`BaseController` / `BaseModel` parents and OOP route classes.

## Run it

```bash
pip install -r requirements.txt
# MySQL must be running. Defaults: root/root @ localhost, database "localguessr"
# (created automatically). Override with env vars, see config.py.
python run.py            # http://localhost:5000
```

Seeded admin: `admin@gmail.com` / `admin123` (change it). 41 starter locations are
inserted on first run; admins manage them at `/admin/locations`.

### Optional keys (set as environment variables, see `config.py`)

| Feature | Variables |
|---|---|
| HD Street View | `GOOGLE_MAPS_API_KEY` + `GOOGLE_SERVER_KEY`, see **Street View on the free tier** below. Without them the game shows a free aerial view. |
| Google login | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`; redirect URI `http://localhost:5000/auth/google/callback` |
| GitHub login | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`; redirect URI `http://localhost:5000/auth/github/callback` |
| Password-reset e-mail | `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`. Unset = the reset link is printed in the server console. |

Social buttons only appear for providers that have credentials.

## Sprint map

| Sprint | Feature | Where |
|---|---|---|
| 1 | User registration | `UserController.register`, `User` model |
| 1 | OAuth social login | `UserController.oauth_login/oauth_callback` (Authlib) |
| 1 | Profile customization | `ProfileController.update_profile` (avatar, colour, bio, country, password) |
| 1 | Password recovery | `UserController.forgot_password/reset_password`, `PasswordReset` model (hashed, one-time, 30 min) |
| 1 | Account deletion | `ProfileController.delete_account` (password or typed `DELETE`) |
| 2 | Performance overview | `/dashboard`, `StatsModel.overview` |
| 2 | Match history log | `/history`, `/history/<code>`, `StatsModel.history/game_detail` |
| 2 | Analytics graphs | `/analytics` + `/analytics/data` (Chart.js) |
| 2 | Public matchmaking | `LobbyController.matchmaking` → `Game.find_open_public` |
| 2 | Private game lobbies | `LobbyController.create_lobby/join_lobby` (6-letter codes) |
| 3 | Real-time lobby chat | `app/sockets/lobbysockets.py` (`chat_message`) |
| 3 | Host settings panel | `update_settings`, `kick_player` (host only) |
| 3 | Player ready system | `set_ready`; host starts, public lobbies auto-start |
| 3 | HD Street View viewer | `static/js/game.js` (Google Street View panorama) |
| 3 | Interactive guessing canvas | Leaflet map in `game.js`, scoring in `GameService` |

## Street View on the free tier

Google's Dynamic Street View was 5,000 free loads/month when this was written (then $14 per 1,000;
check https://developers.google.com/maps/billing-and-pricing/pricing). A billing account is required
even for the free tier. The app is built to stay under the cap:

- Free **metadata** lookups (server key) find a real panorama before a round, so no load is wasted on places without coverage.
- A monthly counter (`streetview_usage` table) reserves one load per player per round. At `STREETVIEW_MONTHLY_LIMIT` (default 4000) rounds switch to the free aerial view. See the count on `/admin/locations`.
- Google's script loads only for rounds that use Street View. The guess map is Leaflet/OpenStreetMap, so no Maps billing.
- Walking along the road is off (each step is another billed load). `STREETVIEW_ALLOW_MOVEMENT=1` turns it on and budgets 4 loads per player.

Google Cloud setup:
1. Create a project, link a billing account, and add a **budget alert** (alerts warn, they do not stop spending).
2. Enable **Maps JavaScript API** and **Street View Static API**.
3. Browser key: restrict to HTTP referrers (`http://localhost:5000/*` plus your domain) and to Maps JavaScript API. Set it as `GOOGLE_MAPS_API_KEY`.
4. Server key: restrict to Street View Static API (and to your server IP once deployed). Set it as `GOOGLE_SERVER_KEY`.
5. In APIs & Services > Quotas, lower the daily quota of Maps JavaScript API as a second safety net.

The counter is our own estimate; Google's Billing reports are the source of truth.

## Layout

```
app/
  models/       database.py (raw SQL), basemodels.py, user/game/chat/stats models
  controllers/  basecontroller.py + one controller per area
  routes/       OOP route classes that register Blueprints
  services/     lobbyservice.py, gameservice.py (round loop, scoring)
  sockets/      Socket.IO handlers for lobby and game
  templates/ static/
tests/          pytest suite (37 tests)
```

## Game rules

Score per round is `5000 · e^(−distance / 1492.7 km)`. A round ends when everyone has
guessed or the timer runs out; players who did not guess get 0. Settings limits live in
`config.py`.

## Tests

```bash
pytest
```

The suite runs on a SQLite stand-in for PyMySQL (`tests/sqlite_shim.py`) so it needs no
database server. It checks application logic, **not** MySQL itself, so also try the app
against a real MySQL server.

## Known limits

- The round's coordinates are sent to the browser (needed to load Street View), so a
  determined player can cheat with dev tools. Fine for a class project, not for ranked play.
- Real-time state lives in one server process. Run a single instance.
- No login rate-limiting yet.
