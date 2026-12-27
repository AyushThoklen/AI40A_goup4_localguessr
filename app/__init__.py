# ============================================================
# SECTION 1: IMPORTS
# Role: Import the libraries, Flask tools, extensions and
# database class required to initialise the application.
# ============================================================

import datetime

from flask import Flask, render_template, redirect, url_for, flash, request
from flask_wtf.csrf import CSRFError

import config
from app.extensions import socketio, csrf, oauth
from app.models.database import Database


# ============================================================
# SECTION 2: OAUTH PROVIDER CONFIGURATION
# Role: Register Google and GitHub login providers only when
# their required credentials are available in config.py.
# ============================================================

def _register_oauth_providers():

    # Google OAuth configuration
    if config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET:
        oauth.register(
            name="google",
            client_id=config.GOOGLE_CLIENT_ID,
            client_secret=config.GOOGLE_CLIENT_SECRET,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )

    # GitHub OAuth configuration
    if config.GITHUB_CLIENT_ID and config.GITHUB_CLIENT_SECRET:
        oauth.register(
            name="github",
            client_id=config.GITHUB_CLIENT_ID,
            client_secret=config.GITHUB_CLIENT_SECRET,
            access_token_url="https://github.com/login/oauth/access_token",
            authorize_url="https://github.com/login/oauth/authorize",
            api_base_url="https://api.github.com/",
            client_kwargs={"scope": "user:email"},
        )


# ============================================================
# SECTION 3: FLASK APPLICATION FACTORY
# Role: Create the Flask application, configure its secret key
# and apply optional test configuration.
# ============================================================

def create_app(test_config=None):

    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY

    # Apply custom configuration when running tests
    if test_config:
        app.config.update(test_config)


    # ========================================================
    # SECTION 4: EXTENSION INITIALISATION
    # Role: Initialise CSRF protection, OAuth authentication
    # and Socket.IO real-time communication.
    # ========================================================

    csrf.init_app(app)
    oauth.init_app(app)

    _register_oauth_providers()

    socketio.init_app(app, async_mode="threading")


    # ========================================================
    # SECTION 5: DATABASE INITIALISATION
    # Role: Create or initialise the database tables inside
    # the Flask application context.
    # ========================================================

    with app.app_context():
        Database.create_tables()


    # ========================================================
    # SECTION 6: BLUEPRINT REGISTRATION
    # Role: Connect different application route modules to
    # Flask so their URLs become available.
    # ========================================================

    from app.routes.userroutes import UserRoutes
    from app.routes.profileroutes import ProfileRoutes
    from app.routes.statsroutes import StatsRoutes
    from app.routes.lobbyroutes import LobbyRoutes
    from app.routes.gameroutes import GameRoutes
    from app.routes.adminroutes import AdminRoutes

    app.register_blueprint(UserRoutes().registerBlueprint())
    app.register_blueprint(ProfileRoutes().registerBlueprint())
    app.register_blueprint(StatsRoutes().registerBlueprint())
    app.register_blueprint(LobbyRoutes().registerBlueprint())
    app.register_blueprint(GameRoutes().registerBlueprint())

    # Admin routes use the /admin URL prefix
    app.register_blueprint(
        AdminRoutes().registerBlueprint(),
        url_prefix="/admin"
    )


    # ========================================================
    # SECTION 7: SOCKET.IO EVENT HANDLERS
    # Role: Register real-time event handlers for lobby chat,
    # player readiness and game guesses.
    # ========================================================

    from app.sockets import register_socket_handlers
    register_socket_handlers()


    # ========================================================
    # SECTION 8: TEMPLATE GLOBAL VARIABLES
    # Role: Make common variables available to all HTML
    # templates without passing them manually from every route.
    # ========================================================

    @app.context_processor
    def inject_globals():
        return {
            "oauth_providers": [
                p for p in ("google", "github")
                if oauth.create_client(p)
            ],
            "current_year": datetime.date.today().year,
        }


    # ========================================================
    # SECTION 9: CUSTOM TEMPLATE FILTERS
    # Role: Provide reusable formatting functions inside
    # Jinja2 HTML templates.
    # ========================================================

    @app.template_filter("epoch")
    def epoch_filter(value):
        """Format a Unix timestamp for display."""

        if not value:
            return "-"

        return datetime.datetime.fromtimestamp(
            int(value)
        ).strftime("%d %b %Y, %H:%M")


    # ========================================================
    # SECTION 10: ERROR HANDLING
    # Role: Handle common application errors and display
    # appropriate messages to users.
    # ========================================================

    # Handle pages that do not exist
    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html",
            code=404,
            message="Page not found."
        ), 404

    # Handle expired or invalid CSRF tokens
    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        flash(
            "Your session expired. Please try again.",
            "warning"
        )

        return redirect(
            request.referrer or url_for("user.home")
        )


    # ========================================================
    # SECTION 11: RETURN APPLICATION
    # Role: Return the fully configured Flask application.
    # ========================================================

    return app
# 12