import datetime

from flask import Flask, render_template, redirect, url_for, flash, request, session
from flask_wtf.csrf import CSRFError

import config
from app.models.socialmodels import is_banned
from app.extensions import socketio, csrf, oauth
from app.models.database import Database


def _register_oauth_providers():
    """Only providers with credentials in config.py are switched on."""
    if config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET:
        oauth.register(
            name="google",
            client_id=config.GOOGLE_CLIENT_ID,
            client_secret=config.GOOGLE_CLIENT_SECRET,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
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


def create_app(test_config=None):
    # STEP 1: Create the Flask application
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY
    if test_config:
        app.config.update(test_config)

    # STEP 2: Extensions (CSRF protection, social login, real-time sockets)
    csrf.init_app(app)
    oauth.init_app(app)
    _register_oauth_providers()
    socketio.init_app(app, async_mode="threading")

    # STEP 3: Initialize database tables
    with app.app_context():
        Database.create_tables()

    # STEP 4: Register route blueprints using OOP route classes
    from app.routes.userroutes import UserRoutes
    from app.routes.profileroutes import ProfileRoutes
    from app.routes.statsroutes import StatsRoutes
    from app.routes.lobbyroutes import LobbyRoutes
    from app.routes.gameroutes import GameRoutes
    from app.routes.adminroutes import AdminRoutes

    from app.routes.socialroutes import SocialRoutes
    app.register_blueprint(SocialRoutes().registerBlueprint())
    app.register_blueprint(UserRoutes().registerBlueprint())
    app.register_blueprint(ProfileRoutes().registerBlueprint())
    app.register_blueprint(StatsRoutes().registerBlueprint())
    app.register_blueprint(LobbyRoutes().registerBlueprint())
    app.register_blueprint(GameRoutes().registerBlueprint())
    app.register_blueprint(AdminRoutes().registerBlueprint(), url_prefix="/admin")

    # STEP 5: Socket.IO event handlers (lobby chat, ready system, guesses)
    from app.sockets import register_socket_handlers
    register_socket_handlers()

    @app.before_request
    def block_banned():
        if "user_id" in session and is_banned(session["user_id"]):
            session.clear()
            flash("This account has been suspended.", "danger")

    # STEP 6: Template helpers and error pages
    @app.context_processor
    def inject_globals():
        return {
            "oauth_providers": [p for p in ("google", "github") if oauth.create_client(p)],
            "current_year": datetime.date.today().year,
        }

    @app.template_filter("epoch")
    def epoch_filter(value):
        """Format a unix timestamp (games.ended_at) for display."""
        if not value:
            return "-"
        return datetime.datetime.fromtimestamp(int(value)).strftime("%d %b %Y, %H:%M")

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        flash("Your session expired. Please try again.", "warning")
        return redirect(request.referrer or url_for("user.home"))

        from app.sockets import voicesockets  # noqa: F401
    return app
# modified