import os

from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == "__main__":
    # HTTPS=1 lets a friend on the same Wi-Fi use the microphone (debug is off then).
    https = os.environ.get("HTTPS") == "1"
    if https or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        from app.services.gameservice import game_service
        game_service.resume_active_games()

    socketio.run(
        app,
        host="0.0.0.0",
        port=5001,
        debug=not https,
        allow_unsafe_werkzeug=True,
        **({"ssl_context": "adhoc"} if https else {}),
    )
#change host url and port number