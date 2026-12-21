"""Shared extension objects, created once and attached to the app in create_app()."""
from authlib.integrations.flask_client import OAuth
from flask_socketio import SocketIO
from flask_wtf.csrf import CSRFProtect

socketio = SocketIO()
csrf = CSRFProtect()
oauth = OAuth()
