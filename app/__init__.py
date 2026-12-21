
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

