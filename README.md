# LocalGuessr

A GeoGuessr-style multiplayer geography game built with Flask, raw PyMySQL, Flask-SocketIO and vanilla JavaScript. The code is organized into routes, controllers, models, services and socket handlers.

## Features

- User registration, login and profile customization
- Optional Google and GitHub sign-in
- Password reset (email delivery is optional)
- Dashboard, match history and analytics
- Public matchmaking and private lobbies with join codes
- Real-time lobby chat, ready status and host controls
- Multiplayer rounds, timed guesses and scoring
- Mapillary location/panorama sourcing
- Optional Google Street View; free aerial imagery fallback
- Admin location management

## Requirements

- Python 3.11 or newer
- MySQL Server 8.x (or compatible MySQL server)
- Git (optional, for collaboration)
- VS Code (recommended)

## Setup on macOS

1. Install Python 3 and MySQL Server. Start the MySQL service.
2. Open Terminal and enter the project directory:

```bash
cd /path/to/LocalGuessr
```

3. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

4. Install dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5. Create your local environment file:

```bash
cp .env.example .env
```

Open `.env` in VS Code and set `SECRET_KEY`, `MYSQL_PASSWORD`, and the API credentials you have. Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated value after `SECRET_KEY=`. Do not share `.env`.

6. Create the MySQL database user/database as appropriate for your local MySQL installation. The configured MySQL user must have permission to create the `localguessr` database and tables. The app creates the database, tables and starter locations on first launch.

7. Start the app:

```bash
python run.py
```

Open http://localhost:5001.

## Setup on Windows

1. Install Python 3 (select **Add Python to PATH**), MySQL Server 8.x and VS Code.
2. Open PowerShell and move into the project directory:

```powershell
cd C:\path\to\LocalGuessr
```

3. Create and activate a virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for this terminal, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5. Create the environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` in VS Code. Set `SECRET_KEY`, `MYSQL_PASSWORD`, and any API credentials. Generate a secret key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated value after `SECRET_KEY=`. Do not share `.env`.

6. Ensure MySQL is running and the configured MySQL user can create the `localguessr` database and tables. The app creates these on first launch.

7. Start the app:

```powershell
python run.py
```

Open http://localhost:5001.

## API keys and optional integrations

The core app starts without optional OAuth, Google Street View, or SMTP credentials. Mapillary and Geoapify credentials are used by location/panorama features; add your own keys in `.env`.

| Integration | Environment variables | Notes |
|---|---|---|
| Mapillary | `MAPILLARY_ACCESS_TOKEN` | Supply your own access token. |
| Geoapify | `GEOAPIFY_API_KEY` | Supply your own API key. |
| Google Street View | `MAPILLARY_ACCESS_TOKEN`, `GEOAPIFY_API_KEY` | Optional. Restrict keys and monitor billing/quotas in Google Cloud. |
| Google sign-in | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Optional. Authorized redirect URI: `http://localhost:5001/auth/google/callback`. |
| GitHub sign-in | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Optional. Authorization callback URL: `http://localhost:5001/auth/github/callback`. |
| Password-reset email | `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | Optional. If `MAIL_SERVER` is blank, reset link is printed in the server terminal. |

For OAuth, add the exact callback URL above to the provider's application settings. If you change `BASE_URL` or the local port, update the callback URL to match the app's actual externally reachable URL.

## Create an administrator

There is no hardcoded default administrator account. After the app has successfully started once (so its database and tables exist), stop the server and run:

```bash
python create_admin.py
```

Enter an admin name, email and a strong password when prompted. The script creates a new admin account and refuses to overwrite an existing email or change its role.

## Tests

The automated tests use a SQLite compatibility shim and do not require MySQL:

```bash
pytest
```

The tests cover application logic; also test the app manually against your own MySQL server and API accounts.

## Working with the code

Open the `LocalGuessr` folder in VS Code. You can edit the Python files, templates, CSS and JavaScript, then restart the Flask server to test changes. Keep `.env` private and never commit it.

Suggested Git workflow for collaboration:

```bash
git checkout -b feature/your-feature
git add .
git commit -m "Describe the change"
git push -u origin feature/your-feature
```

Open a Pull Request on GitHub so changes can be reviewed and merged. Do not commit `.env`, virtual environments, database files or API secrets.

## Project structure

```text
app/
  controllers/  Request/business controllers
  models/       MySQL models and database schema
  routes/       Flask blueprints
  services/     Game, lobby and map services
  sockets/      Real-time Socket.IO handlers
  templates/    Jinja HTML templates
  static/       CSS, JavaScript and audio
tests/          Automated tests
config.py       Environment-based configuration
create_admin.py Interactive first-admin setup
run.py          Development server entry point
```

## Troubleshooting

- **MySQL connection refused:** make sure the MySQL service is running and check `MYSQL_HOST`, `MYSQL_USER` and `MYSQL_PASSWORD`.
- **Access denied / cannot create database:** grant the configured MySQL user permission to create the database, or create it manually and grant table privileges.
- **Missing Python package:** activate `.venv` and run `pip install -r requirements.txt`.
- **OAuth button missing:** the corresponding provider client ID and secret must both be set in `.env`; restart the app after editing.
- **OAuth redirect mismatch:** the callback URL in the provider console must exactly match the URL configured for this app.
- **Map/Street View unavailable:** check the relevant API credentials, provider restrictions, quotas and billing settings. Google Street View is optional.
- **Port 5001 is busy:** stop the other process using that port before starting LocalGuessr.

## Security reminders

- Each developer must create their own `.env` with their own API credentials and database password.
- Never send `.env`, OAuth client secrets, API tokens, database dumps or private keys through chat or GitHub.
- Restrict API keys to the required APIs and origins, and monitor usage.
- This is a development/class project. Do not expose the Flask debug server directly to the public internet.


## Additional social and progression features (merged from v6)
- Friends and friend requests, including lobby invites.
- XP, levels, achievements, and a global leaderboard.
- Player reporting and admin report review.
- Custom map creation and place management.

The game viewer remains Mapillary-based. No Google Maps Street View key is required.


## Mapillary setup (this merged build)
1. Create `.env` from `.env.example`.
2. Set `MAPILLARY_ACCESS_TOKEN` and `GEOAPIFY_API_KEY`.
3. Set your MySQL connection values and a strong `SECRET_KEY`.
4. Install dependencies with `pip install -r requirements.txt`.
5. Start MySQL, then run `python run.py` (default port 5001 in this package).

The game round viewer and panorama selection remain Mapillary-based. The Google Street View
iframe service is not used by the game.

## Merge notes
This package combines the Mapillary friend build with v6's social/progression modules:
friends, invites, leaderboard/XP/achievements, reports/moderation, and custom-map
creation/management. Existing Mapillary panorama selection, game preparation, lobby
chat/ready/settings, music player, and the Mapillary game viewer were retained.
