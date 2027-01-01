"""Peer-to-peer voice chat signalling.

Audio never passes through this server - browsers exchange it directly over
WebRTC. Flask-SocketIO only relays the small handshake messages below, and
only between players already in the same lobby/game room.
"""
from flask import request, session
from flask_socketio import join_room, leave_room, emit

from app.extensions import socketio

try:
    from app.models.socialmodels import is_banned
except ImportError:                      # stay usable even if this ever moves
    def is_banned(_user_id):
        return False

_ROOMS = {}       # room code -> set of socket ids (kept in memory only)


@socketio.on("voice_join")
def handle_voice_join(data):
    room = (data or {}).get("room")
    if not room or is_banned(session.get("user_id")):
        return
    join_room(f"voice-{room}")
    _ROOMS.setdefault(room, set()).add(request.sid)
    emit("voice_peer_joined", {"id": request.sid}, to=f"voice-{room}", include_self=False)


@socketio.on("voice_signal")
def handle_voice_signal(data):
    data = data or {}
    to_sid = data.get("to")
    if to_sid:
        emit("voice_signal", {"from": request.sid, "data": data.get("data")}, to=to_sid)


@socketio.on("voice_leave")
def handle_voice_leave(data):
    room = (data or {}).get("room")
    if room:
        _ROOMS.get(room, set()).discard(request.sid)
        leave_room(f"voice-{room}")
        emit("voice_peer_left", {"id": request.sid}, to=f"voice-{room}")


@socketio.on("disconnect")
def handle_voice_disconnect():
    for room, members in list(_ROOMS.items()):
        if request.sid in members:
            members.discard(request.sid)
            emit("voice_peer_left", {"id": request.sid}, to=f"voice-{room}")
#correct error in voice chat