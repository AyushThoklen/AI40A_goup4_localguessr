```python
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


