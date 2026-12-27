def register_socket_handlers():
    """Importing the modules registers their @socketio.on handlers."""
    from app.sockets import lobbysockets, gamesockets  # noqa: F401
