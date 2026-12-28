from app.models.basemodels import BaseModel
from app.models.database import Database


class ChatMessage(BaseModel):
    """Lobby chat history (so people who join late can see recent messages)."""

    @property
    def table(self):
        return "chat_messages"

    def add(self, game_id, user_id, message):
        db = Database()
        new_id = db.insert(
            "INSERT INTO chat_messages (game_id, user_id, message) VALUES (%s, %s, %s)",
            (game_id, user_id, message),
        )
        db.close()
        return new_id

    def recent(self, game_id, limit=50):
        """The last `limit` messages, oldest first."""
        db = Database()
        rows = db.fetch_all(
            "SELECT m.id, m.user_id, m.message, u.name, u.avatar_emoji, u.avatar_color "
            "FROM chat_messages m JOIN users u ON u.id = m.user_id "
            "WHERE m.game_id = %s ORDER BY m.id DESC LIMIT %s",
            (game_id, limit),
        )
        db.close()
        return list(reversed(rows))

# 12
